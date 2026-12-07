from __future__ import annotations

import base64
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .logger import get_logger
from .utils import ensure_dir

log = get_logger()

# Common One UI / CSC feature toggles.
CSC_PRESETS: Dict[str, Dict[str, str]] = {
    "call_recording": {
        "CscFeature_VoiceCall_ConfigRecording": "RecordingAllowed",
    },
    "network_speed_indicator": {
        "CscFeature_SystemUI_SupportRealTimeNetworkSpeed": "TRUE",
    },
    "camera_shutter_menu": {
        "CscFeature_Camera_ShutterSoundMenu": "TRUE",
    },
    "call_sms_blocking": {
        "CscFeature_Contact_SupportBlockCallSMS": "TRUE",
        "CscFeature_Setting_SupportCallBlock": "TRUE",
    },
    "samsung_internet_adblock": {
        "CscFeature_Web_EnableAdBlocker": "TRUE",
    },
}


def backup_file(path: str | Path) -> Path:
    p = Path(path)
    backup = p.with_suffix(p.suffix + ".bak")
    if p.exists() and not backup.exists():
        shutil.copy2(p, backup)
        log.info("Backup created: %s", backup)
    return backup


def is_plain_xml(data: bytes) -> bool:
    head = data[:200].lstrip()
    return head.startswith(b"<?xml") or head.startswith(b"<") or head.startswith(b"\xef\xbb\xbf<")


def _try_decode_utf8(data: bytes) -> Optional[str]:
    for enc in ("utf-8", "utf-8-sig", "latin-1"):
        try:
            return data.decode(enc)
        except Exception:
            continue
    return None


def _decode_samsung_omc_xor(data: bytes) -> Optional[str]:
    """Best-effort decoder for simple XOR-obfuscated Samsung OMC payloads.

    Some CSC files use single-byte XOR obfuscation. We try common keys and
    accept the result only if it becomes valid-looking XML.
    """
    for key in (0xFF, 0xAA, 0x55, 0xA5, 0x5A, 0x01):
        decoded = bytes(b ^ key for b in data)
        if is_plain_xml(decoded):
            text = _try_decode_utf8(decoded)
            if text and "<" in text:
                return text
    # Try XOR with rolling key "OMC" / "SEC"
    for key_name, key_bytes in (("OMC", b"OMC"), ("SEC", b"SEC"), ("SAMSUNG", b"SAMSUNG")):
        decoded = bytes(b ^ key_bytes[i % len(key_bytes)] for i, b in enumerate(data))
        if is_plain_xml(decoded):
            text = _try_decode_utf8(decoded)
            if text and "<" in text:
                return text
    return None


def decode_csc_content(data: bytes) -> Tuple[str, str]:
    """Return (xml_text, method)."""
    if is_plain_xml(data):
        text = _try_decode_utf8(data)
        if text is None:
            raise ValueError("Failed to decode XML text")
        return text, "plain_xml"

    # Some files are base64-wrapped XML
    try:
        b64 = base64.b64decode(data.strip(), validate=False)
        if is_plain_xml(b64):
            text = _try_decode_utf8(b64)
            if text:
                return text, "base64_xml"
    except Exception:
        pass

    xor = _decode_samsung_omc_xor(data)
    if xor:
        return xor, "xor_obfuscated"

    # Fallback: return as latin-1 for manual inspection (do not claim decoded)
    raise ValueError(
        "CSC file appears encoded in an unsupported Samsung OMC format. "
        "Use an external OMC decoder or provide the plain cscfeature.xml."
    )


def load_cscfeature(path: str | Path) -> Dict[str, object]:
    p = Path(path)
    data = p.read_bytes()
    xml_text, method = decode_csc_content(data)
    # Parse features
    features = parse_cscfeature_xml(xml_text)
    return {"path": str(p), "method": method, "xml": xml_text, "features": features}


def parse_cscfeature_xml(xml_text: str) -> Dict[str, str]:
    """Parse Samsung cscfeature.xml into a flat dict."""
    features: Dict[str, str] = {}
    try:
        root = ET.fromstring(xml_text)
    except Exception:
        # Some cscfeature files are malformed; fallback to regex.
        for m in re.finditer(r"<([A-Za-z0-9_\.]+)>(.*?)</\1>", xml_text, re.DOTALL):
            features[m.group(1)] = m.group(2).strip()
        return features

    # Common structures: <FeatureSet><CscFeature_...>value</CscFeature_...>
    for elem in root.iter():
        tag = elem.tag.strip()
        if tag and elem.text and elem.text.strip() and list(elem) == []:
            features[tag] = elem.text.strip()
    return features


def apply_cscfeature_xml(xml_text: str, updates: Dict[str, str]) -> str:
    """Update or insert feature tags in cscfeature XML text."""
    try:
        root = ET.fromstring(xml_text)
        existing = {elem.tag: elem for elem in root.iter() if list(elem) == []}
        for key, value in updates.items():
            if key in existing and existing[key] is not None:
                existing[key].text = value
            else:
                # Add under root/FeatureSet when present
                parent = root.find("FeatureSet") or root
                node = ET.SubElement(parent, key)
                node.text = value
        # Preserve XML declaration style
        body = ET.tostring(root, encoding="unicode")
        if not body.lstrip().startswith("<?xml"):
            return "<?xml version=\"1.0\" encoding=\"UTF-8\"?>\n" + body + "\n"
        return body + "\n"
    except Exception:
        # Regex fallback
        out = xml_text
        for key, value in updates.items():
            pattern = rf"(<{re.escape(key)}>)(.*?)(</{re.escape(key)}>)"
            if re.search(pattern, out, re.DOTALL):
                out = re.sub(pattern, rf"\g<1>{value}\g<3>", out, flags=re.DOTALL)
            else:
                # insert before closing root
                insert = f"  <{key}>{value}</{key}>\n"
                if "</FeatureSet>" in out:
                    out = out.replace("</FeatureSet>", insert + "</FeatureSet>", 1)
                elif out.rstrip().endswith(">"):
                    out = out.rstrip() + "\n" + insert
        return out


def save_cscfeature(path: str | Path, xml_text: str, make_backup: bool = True) -> Path:
    p = Path(path)
    if make_backup:
        backup_file(p)
    p.write_text(xml_text, encoding="utf-8")
    log.info("CSC feature saved: %s", p)
    return p


def apply_preset(path: str | Path, preset_name: str, enabled: bool = True) -> Dict[str, object]:
    if preset_name not in CSC_PRESETS:
        raise ValueError(f"Unknown preset: {preset_name}")
    updates = CSC_PRESETS[preset_name]
    if not enabled:
        # Disable by setting FALSE / RecordingDisabled where sensible
        updates = {k: ("FALSE" if v.upper() == "TRUE" else "RecordingDisabled") for k, v in updates.items()}
    loaded = load_cscfeature(path)
    new_xml = apply_cscfeature_xml(loaded["xml"], updates)
    save_cscfeature(path, new_xml, make_backup=True)
    return {"preset": preset_name, "enabled": enabled, "updates": updates, "path": str(path)}


def apply_presets(path: str | Path, preset_names: List[str], enabled: bool = True) -> Dict[str, object]:
    loaded = load_cscfeature(path)
    xml_text = loaded["xml"]
    all_updates: Dict[str, str] = {}
    for name in preset_names:
        if name not in CSC_PRESETS:
            raise ValueError(f"Unknown preset: {name}")
        updates = CSC_PRESETS[name]
        if not enabled:
            updates = {k: ("FALSE" if v.upper() == "TRUE" else "RecordingDisabled") for k, v in updates.items()}
        all_updates.update(updates)
        xml_text = apply_cscfeature_xml(xml_text, updates)
    save_cscfeature(path, xml_text, make_backup=True)
    return {"presets": preset_names, "enabled": enabled, "updates": all_updates, "path": str(path)}


def list_presets() -> Dict[str, Dict[str, str]]:
    return {k: dict(v) for k, v in CSC_PRESETS.items()}
