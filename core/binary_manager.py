from __future__ import annotations

import json
import os
import platform
import shutil
import stat
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

# requests is imported lazily inside download_tool(): importing it at startup
# costs ~0.6-0.7s and most app launches never download anything.
from .config import BINARIES_DIR, ROOT_DIR, ensure_app_dirs, get_platform_key, platform_bin_dir
from .logger import get_logger

log = get_logger()

# Logical tool names used by the core.
TOOLS = [
    "7z",
    "simg2img",
    "img2simg",
    "lpunpack",
    "lpmake",
    "lpdump",
    "mkfs.erofs",
    "extract.erofs",
    "fsck.erofs",
    "magiskboot",
    "payload-dumper-go",
    "zipalign",
    "apksigner",
    "signapk",
    "baksmali",
    "smali",
]

# Optional per-platform filename overrides.
NAME_OVERRIDES: Dict[str, Dict[str, str]] = {
    "windows": {
        "7z": "7z.exe",
        "simg2img": "simg2img.exe",
        "img2simg": "img2simg.exe",
        "lpunpack": "lpunpack.exe",
        "lpmake": "lpmake.exe",
        "lpdump": "lpdump.exe",
        "mkfs.erofs": "mkfs.erofs.exe",
        "extract.erofs": "extract.erofs.exe",
        "fsck.erofs": "fsck.erofs.exe",
        "magiskboot": "magiskboot.exe",
        "payload-dumper-go": "payload-dumper-go.exe",
        "zipalign": "zipalign.exe",
        "apksigner": "apksigner.jar",
        "signapk": "signapk.jar",
        "baksmali": "baksmali.jar",
        "smali": "smali.jar",
    },
    "linux_x64": {
        "apksigner": "apksigner.jar",
        "signapk": "signapk",
        "baksmali": "baksmali.jar",
        "smali": "smali.jar",
    },
    "android_arm64": {
        "apksigner": "apksigner.jar",
        "signapk": "signapk",
        "baksmali": "baksmali.jar",
        "smali": "smali.jar",
    },
}


@dataclass
class ToolStatus:
    name: str
    path: Optional[Path]
    exists: bool
    executable: bool
    source: str  # "bundled" | "system" | "missing"


class BinaryManager:
    def __init__(self, base_dir: Path = BINARIES_DIR):
        ensure_app_dirs()
        self.base_dir = base_dir
        self.platform_key = get_platform_key()
        self.bin_dir = platform_bin_dir()

    def tool_filename(self, name: str) -> str:
        return NAME_OVERRIDES.get(self.platform_key, {}).get(name, name)

    def resolve(self, name: str) -> ToolStatus:
        filename = self.tool_filename(name)
        candidates = [
            self.bin_dir / filename,
            ROOT_DIR / "binaries" / self.platform_key / filename,
        ]
        if self.platform_key == "windows":
            candidates += [self.bin_dir / name, ROOT_DIR / "binaries" / self.platform_key / name]
        for bundled in candidates:
            if bundled.exists():
                return ToolStatus(name, bundled, True, os.access(bundled, os.X_OK), "bundled")
        system = shutil.which(filename) or shutil.which(name)
        if system:
            p = Path(system)
            return ToolStatus(name, p, True, os.access(p, os.X_OK), "system")
        return ToolStatus(name, self.bin_dir / filename, False, False, "missing")

    def status_all(self) -> List[ToolStatus]:
        return [self.resolve(t) for t in TOOLS]

    def ensure_executable(self, path: Path) -> None:
        if platform.system().lower() == "windows":
            return
        mode = path.stat().st_mode
        path.chmod(mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    def load_manifest(self, manifest_path: Path) -> Dict:
        return json.loads(manifest_path.read_text(encoding="utf-8"))

    def download_tool(self, name: str, spec, timeout: int = 300) -> Path:
        """Download/install a tool.

        ``spec`` is either a URL string or a dict:
            {"url": "...", "archive": "zip"|"tar.gz"|"tar.xz", "member": "path/inside"}
        """
        import requests  # lazy: avoid ~0.7s startup cost when no download is needed

        if isinstance(spec, dict):
            url = str(spec.get("url") or "")
            archive = spec.get("archive")
            member = spec.get("member")
        else:
            url, archive, member = str(spec), None, None
        if not url:
            raise ValueError(f"No download URL configured for {name}")

        dest = self.bin_dir / self.tool_filename(name)
        dest.parent.mkdir(parents=True, exist_ok=True)
        log.info("Downloading %s -> %s", url, dest)

        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            raw = Path(tmp) / "download"
            with requests.get(url, stream=True, timeout=timeout) as r:
                r.raise_for_status()
                with open(raw, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1024 * 256):
                        if chunk:
                            f.write(chunk)

            if archive:
                if not member:
                    raise ValueError(f"Archive for {name} needs a 'member' entry")
                if archive == "zip":
                    import zipfile

                    with zipfile.ZipFile(raw) as z:
                        with z.open(str(member)) as src, open(dest, "wb") as out:
                            out.write(src.read())
                elif archive in ("tar.gz", "tgz", "tar.xz", "tar.bz2", "tar"):
                    import tarfile

                    mode = "r:*"
                    with tarfile.open(raw, mode) as t:
                        src = t.extractfile(str(member))
                        if src is None:
                            raise FileNotFoundError(f"{member} not found in {url}")
                        with src, open(dest, "wb") as out:
                            out.write(src.read())
                else:
                    raise ValueError(f"Unsupported archive type: {archive}")
            else:
                # shutil.move handles cross-device moves (e.g. Windows temp on
                # C: while the workspace and binaries live on D:).
                shutil.move(str(raw), str(dest))

        self.ensure_executable(dest)
        log.info("Tool ready: %s", dest)
        return dest

    def install_from_manifest(self, manifest_path: Path) -> List[Path]:
        """Install missing tools for the current platform from a manifest.

        Manifest format:
            {"windows": {"magiskboot": "https://..."},
             "linux_x64": {"payload-dumper-go": {"url": "...", "archive": "tar.gz", "member": "payload-dumper-go"}}}
        """
        manifest = self.load_manifest(manifest_path)
        platform_map = manifest.get(self.platform_key, {})
        installed: List[Path] = []
        for name, spec in platform_map.items():
            if not spec:
                continue
            if self.resolve(name).exists:
                log.info("Tool already available: %s", name)
                continue
            try:
                installed.append(self.download_tool(name, spec))
            except Exception as e:
                log.error("Failed to download %s: %s", name, e)
        return installed

    def ensure_tool(self, name: str, auto_download: bool = True) -> Optional[Path]:
        """Return the tool path, downloading it from the manifest when missing.

        The manifest is `binaries/manifest.json` (see manifest.example.json).
        Downloads only happen when the tool is actually needed.
        """
        status = self.resolve(name)
        if status.exists and status.path:
            return status.path
        if not auto_download:
            return None
        manifest_path = self.base_dir / "manifest.json"
        if not manifest_path.exists():
            return None
        try:
            manifest = self.load_manifest(manifest_path)
            url = (manifest.get(self.platform_key) or {}).get(name)
            if not url:
                return None
            return self.download_tool(name, url)
        except Exception as e:
            log.error("Could not auto-install %s: %s", name, e)
            return None

    def summary(self) -> Dict[str, Dict[str, object]]:
        out: Dict[str, Dict[str, object]] = {}
        for s in self.status_all():
            out[s.name] = {
                "exists": s.exists,
                "path": str(s.path) if s.path else None,
                "source": s.source,
                "executable": s.executable,
            }
        return out
