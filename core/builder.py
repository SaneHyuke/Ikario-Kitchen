from __future__ import annotations

import shutil
import stat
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
        # Shell update-binary compatible with TWRP/OrangeFox recovery environments.
        (staging / "META-INF" / "com" / "google" / "android" / "update-binary").write_text(
            """#!/sbin/sh
# Ikario Kitchen flashable ZIP (shell update-binary)
# Compatible with TWRP/OrangeFox (shell-based updater).

OUTFD="$2"
ZIPFILE="$3"

ui_print() {
  if [ -n "$OUTFD" ]; then
    echo "ui_print $1" > /proc/self/fd/$OUTFD 2>/dev/null || echo "ui_print $1"
    echo "ui_print" > /proc/self/fd/$OUTFD 2>/dev/null || true
  else
    echo "$1"
  fi
}

abort() {
  ui_print "ERROR: $1"
  exit 1
}

getprop() {
  if command -v getprop >/dev/null 2>&1; then
    command getprop "$1" 2>/dev/null
  elif [ -f /default.prop ]; then
    grep "^$1=" /default.prop 2>/dev/null | cut -d= -f2-
  fi
}

find_block() {
  local name="$1"
  local slot="$2"
  if [ -n "$slot" ]; then
    for p in "/dev/block/by-name/${name}_${slot}" "/dev/block/mapper/${name}_${slot}" "/dev/block/bootdevice/by-name/${name}_${slot}"; do
      [ -e "$p" ] && echo "$p" && return 0
    done
  fi
  for p in "/dev/block/by-name/${name}" "/dev/block/mapper/${name}" "/dev/block/bootdevice/by-name/${name}"; do
    [ -e "$p" ] && echo "$p" && return 0
  done
  return 1
}

flash_image() {
  local img="$1"
  local part="$2"
  local block
  block=$(find_block "$part" "$SLOT")
  if [ -z "$block" ]; then
    ui_print "- Skipping $part (block not found)"
    return 0
  fi
  ui_print "- Flashing $part -> $block"
  if command -v dd >/dev/null 2>&1; then
    dd if="$img" of="$block" bs=4M conv=fsync 2>/dev/null || dd if="$img" of="$block" bs=4096 conv=fsync || abort "Failed flashing $part"
  elif command -v flash_image >/dev/null 2>&1; then
    flash_image "$block" "$img" || abort "Failed flashing $part"
  else
    cat "$img" > "$block" || abort "Failed flashing $part"
  fi
  sync
}

ui_print "================================="
ui_print " Ikario Kitchen - Flashable ROM  "
ui_print "================================="

SLOT=$(getprop ro.boot.slot_suffix)
[ -z "$SLOT" ] && SLOT=$(getprop ro.boot.slot)
if [ -n "$SLOT" ] && [ "$SLOT" != "_a" ] && [ "$SLOT" != "_b" ]; then
  SLOT="_${SLOT}"
fi
[ -n "$SLOT" ] && ui_print "Detected slot: $SLOT"

TMPDIR=/tmp/ikario_install
rm -rf "$TMPDIR"
mkdir -p "$TMPDIR" || abort "Cannot create temp dir"

ui_print "Extracting package..."
unzip -o "$ZIPFILE" "images/*" -d "$TMPDIR" >/dev/null 2>&1 || abort "Failed to extract ZIP"

if [ ! -d "$TMPDIR/images" ]; then
  ui_print "No images/ directory found. Nothing to flash."
  rm -rf "$TMPDIR"
  exit 0
fi

for img in "$TMPDIR"/images/*.img; do
  [ -f "$img" ] || continue
  base=$(basename "$img")
  part="${base%.img}"
  case "$part" in
    super)
      flash_image "$img" "super"
      ;;
    *)
      flash_image "$img" "$part"
      ;;
  esac
done

rm -rf "$TMPDIR"
ui_print "Done."
exit 0
""",
            encoding="utf-8",
        )

        with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for file in staging.rglob("*"):
                if file.is_file():
                    arc = file.relative_to(staging)
                    info = zipfile.ZipInfo(str(arc))
                    info.compress_type = zipfile.ZIP_DEFLATED
                    if arc.as_posix().endswith("update-binary") or arc.as_posix().endswith("updater-script"):
                        info.external_attr = (0o755 << 16)
                    else:
                        info.external_attr = (0o644 << 16)
                    z.writestr(info, file.read_bytes())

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
