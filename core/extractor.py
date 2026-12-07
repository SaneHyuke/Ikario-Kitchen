from __future__ import annotations

import shutil
import zipfile
import tarfile
from pathlib import Path
from typing import Dict, Optional

from .binary_manager import BinaryManager
from .config import PARTITIONS_COMMON
from .logger import get_logger
from .utils import ensure_dir, run_cmd

log = get_logger()


class Extractor:
    def __init__(self, binaries: Optional[BinaryManager] = None):
        self.binaries = binaries or BinaryManager()

    def detect_type(self, source: Path) -> str:
        name = source.name.lower()
        if name.endswith(".tar.md5"):
            return "tar_md5"
        if name.endswith(".tar"):
            return "tar"
        if name.endswith(".zip"):
            return "zip"
        if name.endswith(".ozip"):
            return "ozip"
        if name == "payload.bin" or name.endswith("payload.bin"):
            return "payload"
        if name.endswith(".img"):
            # Heuristic: super.img is dynamic; others treated as partition images.
            if "super" in name:
                return "super_img"
            return "partition_img"
        return "unknown"

    def extract(self, source: str, out_dir: str) -> Dict[str, object]:
        src = Path(source)
        out = ensure_dir(Path(out_dir))
        if not src.exists():
            raise FileNotFoundError(f"Source not found: {src}")
        kind = self.detect_type(src)
        log.info("Detected input type: %s (%s)", kind, src.name)

        if kind == "zip":
            return self._extract_zip(src, out)
        if kind in ("tar", "tar_md5"):
            return self._extract_tar(src, out)
        if kind == "payload":
            return self._extract_payload(src, out)
        if kind == "super_img":
            return self._extract_super(src, out)
        if kind == "partition_img":
            return self._extract_partition_image(src, out)
        if kind == "ozip":
            return self._extract_ozip(src, out)
        raise ValueError(f"Unsupported input type for: {src.name}")

    def _extract_zip(self, src: Path, out: Path) -> Dict[str, object]:
        with zipfile.ZipFile(src, "r") as z:
            z.extractall(out)
        log.info("ZIP extracted to %s", out)
        # Auto-handle payload.bin inside ROM zips.
        payload = next(out.rglob("payload.bin"), None)
        extracted_payload = None
        if payload:
            log.info("payload.bin found inside ZIP, extracting partitions...")
            extracted_payload = self._extract_payload(payload, out / "payload_extracted")
        return {"type": "zip", "output": str(out), "payload": extracted_payload}

    def _extract_tar(self, src: Path, out: Path) -> Dict[str, object]:
        # tar.md5 is a tar with md5 suffix; tarfile can usually open it in stream mode.
        mode = "r:*"
        with tarfile.open(src, mode) as t:
            def is_safe(member: tarfile.TarInfo) -> bool:
                member_path = (out / member.name).resolve()
                return str(member_path).startswith(str(out.resolve()))
            members = [m for m in t.getmembers() if is_safe(m)]
            t.extractall(out, members=members)
        log.info("TAR extracted to %s", out)
        return {"type": "tar", "output": str(out)}

    def _extract_payload(self, src: Path, out: Path) -> Dict[str, object]:
        ensure_dir(out)
        tool = self.binaries.resolve("payload-dumper-go")
        if not tool.exists:
            raise RuntimeError(
                "payload-dumper-go not found. Add it via Settings > Binaries or place it in the platform bin folder."
            )
        run_cmd([tool.path, "-o", out, src])
        log.info("payload.bin extracted to %s", out)
        return {"type": "payload", "output": str(out)}

    def _extract_super(self, src: Path, out: Path) -> Dict[str, object]:
        ensure_dir(out)
        lpunpack = self.binaries.resolve("lpunpack")
        if not lpunpack.exists:
            raise RuntimeError("lpunpack not found. Add it via Settings > Binaries.")
        run_cmd([lpunpack.path, src, out])
        log.info("super.img unpacked to %s", out)
        return {"type": "super_img", "output": str(out), "images": self.list_images(out)}

    def _extract_partition_image(self, src: Path, out: Path) -> Dict[str, object]:
        # Copy the image into the work dir for further processing.
        dest = out / src.name
        if src.resolve() != dest.resolve():
            shutil.copy2(src, dest)
        log.info("Partition image staged: %s", dest)
        return {"type": "partition_img", "output": str(out), "image": str(dest)}

    def _extract_ozip(self, src: Path, out: Path) -> Dict[str, object]:
        # OZIP decryption requires ozipdecrypt (external). We provide a clear hook point.
        tool = shutil.which("ozipdecrypt") or shutil.which("ozipdecrypt.py")
        if not tool:
            raise RuntimeError(
                "OZIP detected but no ozipdecrypt tool was found. Install ozipdecrypt and retry, or convert OZIP externally."
            )
        ensure_dir(out)
        # Common ozipdecrypt usage: ozipdecrypt <file>
        run_cmd([tool, str(src)], cwd=out)
        # After decrypt, look for resulting zip
        zips = list(out.glob("*.zip"))
        if zips:
            return self._extract_zip(zips[0], out / "extracted")
        return {"type": "ozip", "output": str(out)}

    def list_images(self, folder: str | Path) -> list[str]:
        p = Path(folder)
        if not p.exists():
            return []
        imgs = []
        for f in sorted(p.rglob("*.img")):
            imgs.append(str(f))
        return imgs

    def find_known_partitions(self, folder: str | Path) -> Dict[str, str]:
        found: Dict[str, str] = {}
        p = Path(folder)
        for name in PARTITIONS_COMMON:
            for ext in (".img", ".img.lz4", ".mbn", ".bin"):
                cand = next(p.rglob(f"{name}{ext}"), None)
                if cand:
                    found[name] = str(cand)
                    break
        return found
