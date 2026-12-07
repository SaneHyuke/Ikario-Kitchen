from __future__ import annotations

import shutil
import zipfile
from pathlib import Path
from typing import Dict, List, Optional

from .binary_manager import BinaryManager
from .logger import get_logger
from .partition import PartitionManager
from .utils import ensure_dir, run_cmd

log = get_logger()

UPDATER_SCRIPT_TEMPLATE = """ui_print("=================================");
ui_print(" Ikario Kitchen - Flashable ROM  ");
ui_print("=================================");
ui_print("Mounting partitions...");
# Device-specific mount/update logic should be customized.
{payload_steps}
ui_print("Done.");
set_progress(1.000000);
"""


class Builder:
    def __init__(self, binaries: Optional[BinaryManager] = None):
        self.binaries = binaries or BinaryManager()
        self.partition_mgr = PartitionManager(self.binaries)

    def build_partition_image(
        self,
        source_dir: str | Path,
        output_image: str | Path,
        fs: str = "erofs",
        label: str = "",
        mount_point: str = "/",
    ) -> Dict[str, object]:
        return self.partition_mgr.repack_partition(
            source_dir=source_dir,
            output_image=output_image,
            fs=fs,
            mount_point=mount_point,
            label=label,
        )

    def build_super(self, partition_images: Dict[str, str], output_image: str | Path) -> Dict[str, object]:
        return self.partition_mgr.repack_super(partition_images=partition_images, output_image=output_image)

    def build_flashable_zip(
        self,
        output_zip: str | Path,
        partition_images: List[str],
        updater_script: Optional[str] = None,
        include_raw_images: bool = True,
    ) -> Dict[str, object]:
        out = Path(output_zip)
        ensure_dir(out.parent)
        staging = out.parent / "_zip_staging"
        if staging.exists():
            shutil.rmtree(staging)
        (staging / "META-INF" / "com" / "google" / "android").mkdir(parents=True, exist_ok=True)
        (staging / "images").mkdir(parents=True, exist_ok=True)

        copied = []
        for img in partition_images:
            p = Path(img)
            if p.exists() and include_raw_images:
                shutil.copy2(p, staging / "images" / p.name)
                copied.append(p.name)

        payload_steps = "\n".join([f'ui_print("Installing {name}...");' for name in copied]) or 'ui_print("No images included.");'
        script = updater_script or UPDATER_SCRIPT_TEMPLATE.format(payload_steps=payload_steps)
        (staging / "META-INF" / "com" / "google" / "android" / "updater-script").write_text(script, encoding="utf-8")
        # update-binary placeholder: real device builds should include a compatible update-binary.
        (staging / "META-INF" / "com" / "google" / "android" / "update-binary").write_text(
            "#!/sbin/sh\n# Placeholder update-binary. Replace with a device-compatible binary.\nexit 0\n",
            encoding="utf-8",
        )

        with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for file in staging.rglob("*"):
                if file.is_file():
                    z.write(file, file.relative_to(staging))

        shutil.rmtree(staging, ignore_errors=True)
        log.info("Flashable ZIP created: %s", out)
        return {"output": str(out), "images": copied}

    def build_tar(self, output_tar: str | Path, files: List[str]) -> Dict[str, object]:
        out = Path(output_tar)
        ensure_dir(out.parent)
        # Use system tar when available for md5 workflows? For now plain tar.
        import tarfile

        with tarfile.open(out, "w") as t:
            for f in files:
                p = Path(f)
                if p.exists():
                    t.add(p, arcname=p.name)
        log.info("TAR created: %s", out)
        return {"output": str(out), "count": len(files)}
