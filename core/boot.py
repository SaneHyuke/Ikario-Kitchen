from __future__ import annotations

import re
import shutil
from pathlib import Path
from typing import Dict, Optional

from .binary_manager import BinaryManager
from .logger import get_logger
from .utils import ensure_dir, run_cmd

log = get_logger()

AVB_FLAGS = ("avb", "avb_keys", "avb=vbmeta", "avb=vbmeta_system")
VERITY_TOKENS = ("verify", "support_scfs", "veritykeyid")


class BootManager:
    def __init__(self, binaries: Optional[BinaryManager] = None):
        self.binaries = binaries or BinaryManager()

    def _magiskboot(self) -> Path:
        tool = self.binaries.resolve("magiskboot")
        if not tool.exists or not tool.path:
            raise RuntimeError("magiskboot not found. Add it in Settings > Binaries.")
        return tool.path

    def unpack(self, image: str | Path, out_dir: str | Path) -> Dict[str, object]:
        img = Path(image).resolve()
        out = ensure_dir(Path(out_dir))
        magiskboot = self._magiskboot()
        # magiskboot unpack writes to cwd
        run_cmd([magiskboot, "unpack", img], cwd=out)
        log.info("Boot image unpacked: %s -> %s", img.name, out)
        return {"image": str(img), "output": str(out), "files": sorted([p.name for p in out.iterdir()])}

    def repack(self, unpack_dir: str | Path, output_image: str | Path) -> Dict[str, object]:
        unpack = Path(unpack_dir)
        out = Path(output_image)
        ensure_dir(out.parent)
        magiskboot = self._magiskboot()
        run_cmd([magiskboot, "repack", unpack], cwd=unpack)
        # magiskboot creates new-boot.img in cwd
        new_img = unpack / "new-boot.img"
        if not new_img.exists():
            # Some variants name differently
            candidates = list(unpack.glob("new-*.img"))
            if not candidates:
                raise RuntimeError("magiskboot repack completed but no new-boot.img was produced.")
            new_img = candidates[0]
        shutil.copy2(new_img, out)
        log.info("Boot image repacked: %s", out)
        return {"output": str(out), "source": str(new_img)}

    def patch_fstab_remove_verity(self, fstab_path: str | Path) -> Dict[str, object]:
        """Remove avb/dm-verity/forceencrypt flags from fstab lines (best-effort)."""
        p = Path(fstab_path)
        if not p.exists():
            raise FileNotFoundError(f"fstab not found: {p}")
        original = p.read_text(encoding="utf-8", errors="ignore")
        lines = []
        changed = 0
        for line in original.splitlines():
            new = line
            if line.strip() and not line.strip().startswith("#"):
                # Remove common verity/avb flags.
                new = re.sub(r",?avb(?:=[^,\s]*)?", "", new)
                new = re.sub(r",?verify(?:=[^,\s]*)?", "", new)
                new = re.sub(r",?support_scfs(?:=[^,\s]*)?", "", new)
                # Replace forceencrypt/fileencryption with encryptable where safe.
                new = re.sub(r"fileencryption=[^,\s]+", "encryptable=footer", new)
                new = re.sub(r"forceencrypt=[^,\s]+", "encryptable=footer", new)
                new = re.sub(r",,", ",", new)
            if new != line:
                changed += 1
            lines.append(new)
        patched = "\n".join(lines) + ("\n" if original.endswith("\n") else "")
        backup = p.with_suffix(p.suffix + ".bak")
        if not backup.exists():
            shutil.copy2(p, backup)
        p.write_text(patched, encoding="utf-8")
        log.info("Patched fstab: %s (%d lines changed)", p, changed)
        return {"file": str(p), "changed_lines": changed, "backup": str(backup)}

    def find_fstab_files(self, ramdisk_dir: str | Path) -> list[str]:
        root = Path(ramdisk_dir)
        return [str(p) for p in root.rglob("fstab*") if p.is_file()]
