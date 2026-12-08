from __future__ import annotations

import os
import re
import shutil
from pathlib import Path
from typing import Dict, Optional

from .binary_manager import BinaryManager
from .logger import get_logger
from .utils import ensure_dir, run_cmd

log = get_logger()


class PartitionManager:
    def __init__(self, binaries: Optional[BinaryManager] = None):
        self.binaries = binaries or BinaryManager()

    def detect_fs(self, image: str | Path) -> str:
        """Best-effort filesystem detection using magic bytes/tools."""
        p = Path(image)
        with open(p, "rb") as f:
            head = f.read(1024 * 1024)
        # EROFS magic 0xE2E1F5E0 at offset 1024. Some images store it
        # big-endian (e2 e1 f5 e0) instead of little-endian (e0 f5 e1 e2).
        if len(head) > 1024 + 4:
            magic = head[1024:1028]
            if magic in (b"\xe0\xf5\xe1\xe2", b"\xe2\xe1\xf5\xe0"):
                return "erofs"
        # EXT4 superblock magic 0xEF53 at offset 1080
        if len(head) > 1082:
            if head[1080:1082] == b"\x53\xef":
                return "ext4"
        # F2FS magic 0xF2F52010 at offset 1024
        if len(head) > 1028:
            if head[1024:1028] == b"\x10\x20\xf5\xf2":
                return "f2fs"
        # Fallback: try blkid/file command
        file_cmd = shutil.which("file")
        if file_cmd:
            try:
                proc = run_cmd([file_cmd, "-b", p], check=False)
                out = (proc.stdout or "").lower()
                if "erofs" in out:
                    return "erofs"
                if "ext4" in out or "ext2" in out:
                    return "ext4"
                if "f2fs" in out:
                    return "f2fs"
            except Exception:
                pass
        return "unknown"

    def extract_partition(self, image: str | Path, out_dir: str | Path, fs: Optional[str] = None) -> Dict[str, object]:
        img = Path(image)
        out = ensure_dir(Path(out_dir))
        fs_type = fs or self.detect_fs(img)
        log.info("Extracting %s (fs=%s) -> %s", img.name, fs_type, out)

        if fs_type == "erofs":
            tool = self.binaries.resolve("extract.erofs")
            if tool.exists and tool.path:
                # extract.erofs -x -i <img> -o <out>
                run_cmd([tool.path, "-x", "-i", img, "-o", out])
                return {"fs": "erofs", "image": str(img), "output": str(out), "method": "extract.erofs"}
            # Fallback: fsck.erofs can extract with --extract=<dir> on many distros
            fsck = shutil.which("fsck.erofs")
            if fsck:
                run_cmd([fsck, f"--extract={out}", "--overwrite", img])
                return {"fs": "erofs", "image": str(img), "output": str(out), "method": "fsck.erofs"}
            raise RuntimeError(
                "extract.erofs not found and fsck.erofs is unavailable. Add extract.erofs in Settings > Binaries."
            )

        if fs_type in ("ext4", "f2fs"):
            # Preferred: 7z can extract many ext images; fallback to debugfs/fuse tools if present.
            seven = self.binaries.resolve("7z")
            if seven.exists:
                run_cmd([seven.path, "x", f"-o{out}", "-y", img])
                return {"fs": fs_type, "image": str(img), "output": str(out), "method": "7z"}
            # Linux fallbacks
            if shutil.which("debugfs") and fs_type == "ext4":
                # debugfs is not ideal for full extraction; advise mounting.
                raise RuntimeError(
                    "EXT4 image detected but no 7z extractor found. Install 7z or mount the image on Linux to extract."
                )
            raise RuntimeError(f"No extractor available for {fs_type}. Provide 7z or a platform-specific extractor.")

        raise RuntimeError(f"Unsupported/unknown filesystem for {img.name} (detected: {fs_type}).")

    def repack_partition(
        self,
        source_dir: str | Path,
        output_image: str | Path,
        fs: str = "erofs",
        mount_point: str = "/",
        label: str = "",
        compression: str = "lz4hc",
        extra_args: Optional[list[str]] = None,
    ) -> Dict[str, object]:
        src = Path(source_dir)
        out_img = Path(output_image)
        ensure_dir(out_img.parent)
        extra_args = extra_args or []
        fs = fs.lower()

        if fs == "erofs":
            tool = self.binaries.resolve("mkfs.erofs")
            if not tool.exists:
                raise RuntimeError("mkfs.erofs not found. Add it in Settings > Binaries.")
            cmd = [tool.path, "-z", compression]
            if label:
                cmd += ["-L", label]
            # Preserve SELinux contexts when config files are present in project.
            fs_config = src.parent / f"{src.name}_fs_config.txt"
            file_contexts = src.parent / f"{src.name}_file_contexts.txt"
            if fs_config.exists():
                cmd += ["--fs-config-file", fs_config]
            if file_contexts.exists():
                cmd += ["--file-contexts", file_contexts]
            cmd += extra_args
            cmd += [out_img, src]
            run_cmd(cmd)
            return {"fs": "erofs", "output": str(out_img)}

        if fs == "ext4":
            mkfs = shutil.which("make_ext4fs") or shutil.which("mke2fs")
            if not mkfs:
                raise RuntimeError("No EXT4 builder found (make_ext4fs/mke2fs). Install one or use EROFS repack.")
            # Simple mke2fs+populate path is distro-dependent; keep a clear, explicit command.
            if Path(mkfs).name == "make_ext4fs":
                cmd = [mkfs, "-L", label or src.name, "-a", mount_point, str(out_img), str(src)]
                run_cmd(cmd)
                return {"fs": "ext4", "output": str(out_img)}
            raise RuntimeError(
                "mke2fs was found but automatic populate is not wired for this host. Use make_ext4fs or repack on Linux with a supported tool."
            )

        if fs == "f2fs":
            mkfs = shutil.which("mkfs.f2fs")
            sload = shutil.which("sload.f2fs")
            if not mkfs or not sload:
                raise RuntimeError("mkfs.f2fs/sload.f2fs not found. Install f2fs-tools.")
            # Size must be provided by caller in real flows; create a sparse default.
            size_bytes = self._dir_size(src) + 256 * 1024 * 1024
            with open(out_img, "wb") as f:
                f.truncate(size_bytes)
            run_cmd([mkfs, "-f", "-l", label or src.name, out_img])
            run_cmd([sload, "-f", src, "-t", mount_point, out_img])
            return {"fs": "f2fs", "output": str(out_img), "size": size_bytes}

        raise ValueError(f"Unsupported target fs: {fs}")

    def _dir_size(self, path: Path) -> int:
        total = 0
        for root, _, files in os.walk(path):
            for name in files:
                try:
                    total += (Path(root) / name).stat().st_size
                except FileNotFoundError:
                    pass
        return total

    def repack_super(
        self,
        partition_images: Dict[str, str],
        output_image: str | Path,
        metadata_size: int = 65536,
        super_name: str = "super",
        group_name: str = "group_auto",
        device_size: int = 0,
    ) -> Dict[str, object]:
        """Repack dynamic super.img using lpmake. partition_images: {name: image_path}."""
        lpmake = self.binaries.resolve("lpmake")
        if not lpmake.exists:
            raise RuntimeError("lpmake not found. Add it in Settings > Binaries.")
        out = Path(output_image)
        ensure_dir(out.parent)

        sizes = {name: Path(p).stat().st_size for name, p in partition_images.items()}
        total = sum(sizes.values())
        # Add slack for metadata/alignment.
        if device_size <= 0:
            device_size = total + 16 * 1024 * 1024

        cmd = [
            lpmake.path,
            "--metadata-size", str(metadata_size),
            "--super-name", super_name,
            "--device", f"{super_name}:{device_size}",
            "--metadata-slots", "2",
            "--group", f"{group_name}:{device_size}",
            "--output", out,
        ]
        for name, img_path in partition_images.items():
            cmd += ["--partition", f"{name}:readonly:{sizes[name]}:{group_name}"]
            cmd += ["--image", f"{name}={img_path}"]

        run_cmd(cmd)
        log.info("super.img repacked: %s", out)
        return {"output": str(out), "device_size": device_size, "partitions": sizes}
