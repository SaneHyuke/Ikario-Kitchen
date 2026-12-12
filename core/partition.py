from __future__ import annotations

import os
import re
import shutil
from difflib import SequenceMatcher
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
            # Fallback: fsck.erofs can extract with --extract=<dir> on many distros.
            # ensure_tool cobre binário baixado, PATH e diretórios do sistema (/usr/sbin etc.).
            fsck = self.binaries.ensure_tool("fsck.erofs")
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

    def _erofs_layout(self, src: Path) -> tuple[Path, Optional[Path], Optional[Path], Optional[str]]:
        """Detect ``extract.erofs`` output layout and SELinux config.

        extract.erofs writes::

            <out>/config/<partition>_fs_config
            <out>/config/<partition>_file_contexts
            <out>/config/<partition>_fs_options   (original mkfs.erofs command)
            <out>/<partition>/...                 (real filesystem root)

        Users also point directly at ``<out>/<partition>`` or at a plain
        directory. Returns ``(root, fs_config, file_contexts, mount_point)``.
        """
        name = src.name
        root = src
        if (src / name).is_dir() and (src / "config").is_dir():
            root = src / name
        config_dirs = [src / "config", src.parent / "config"]

        def _find(suffix: str) -> Optional[Path]:
            for folder in config_dirs:
                candidate = folder / f"{name}_{suffix}"
                if candidate.is_file():
                    return candidate
            for candidate in (src.parent / f"{name}_{suffix}.txt", src / f"{name}_{suffix}.txt"):
                if candidate.is_file():
                    return candidate
            return None

        fs_config = _find("fs_config")
        file_contexts = _find("file_contexts")
        mount = None
        options = _find("fs_options")
        if options is not None:
            try:
                text = options.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                text = ""
            match = re.search(r"--mount-point[= ](\S+)", text)
            if match:
                mount = match.group(1).strip()
        return root, fs_config, file_contexts, mount

    def _merge_erofs_config(
        self,
        root: Path,
        fs_config: Optional[Path],
        file_contexts: Optional[Path],
        mount: str,
        work_dir: Path,
    ) -> tuple[Optional[Path], Optional[Path]]:
        """Regenerate fs_config/file_contexts so they cover the current tree.

        The files saved next to an extracted partition describe the original
        image. After porting/modifying files the tree gains and loses paths and
        Android's ``mkfs.erofs`` aborts when a path is missing from the
        fs_config. New paths inherit sane defaults (and the SELinux label of the
        nearest parent directory); original entries are preserved verbatim.
        """
        if fs_config is None and file_contexts is None:
            return fs_config, file_contexts

        prefix = (mount or "/").strip("/")

        def fs_key(rel: str) -> str:
            if not rel:
                return prefix or "/"
            return f"{prefix}/{rel}" if prefix else rel

        def fc_key(rel: str) -> str:
            if not rel:
                return f"/{prefix}" if prefix else "/"
            return f"/{prefix}/{rel}" if prefix else f"/{rel}"

        fs_lines: Dict[str, str] = {}
        if fs_config and fs_config.is_file():
            for line in fs_config.read_text(encoding="utf-8", errors="ignore").splitlines():
                parts = line.split()
                if parts:
                    fs_lines[parts[0].rstrip("/") or "/"] = line.rstrip()

        def unescape_fc(path: str) -> str:
            return re.sub(r"\\(.)", r"\1", path)

        # key: unescaped path -> (original escaped path, context)
        fc_lines: Dict[str, tuple[str, str]] = {}
        if file_contexts and file_contexts.is_file():
            for line in file_contexts.read_text(encoding="utf-8", errors="ignore").splitlines():
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.split(None, 1)
                if len(parts) == 2:
                    raw = parts[0].rstrip("/") or "/"
                    fc_lines[unescape_fc(raw)] = (raw, parts[1].strip())

        # Existing labels grouped by directory, for sibling-similarity matching
        # (e.g. a renamed HAL service keeps its *_exec label).
        dir_ctx: Dict[str, list[tuple[str, str]]] = {}
        for fc_path, (_raw, context) in fc_lines.items():
            folder, _, base = fc_path.rpartition("/")
            dir_ctx.setdefault(folder, []).append((base, context))

        tree: list[tuple[str, Path]] = [("", root)]
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames.sort()
            filenames.sort()
            base = Path(dirpath)
            for name in dirnames + filenames:
                path = base / name
                tree.append((path.relative_to(root).as_posix(), path))

        out_fs: list[str] = []
        out_fc: list[str] = []
        added_fs = added_fc = 0
        default_ctx = f"u:object_r:{prefix or 'vendor'}_file:s0"
        meta = re.compile(r"([.^$*+?()\[\]{}|\\])")

        def escape_fc(path: str) -> str:
            # file_contexts entries are regexes: literal names like "bin/["
            # or "libc++_shared.so" must be escaped or selabel fails to load.
            return meta.sub(r"\\\1", path)

        for rel, path in tree:
            key = fs_key(rel)
            line = fs_lines.get(key)
            if line is None:
                try:
                    is_dir = path.is_dir()
                except OSError:
                    is_dir = False
                try:
                    mode = path.lstat().st_mode
                except OSError:
                    mode = 0
                perms = "0755" if is_dir or (mode & 0o111) else "0644"
                gid = 2000 if is_dir and prefix else 0
                line = f"{key} 0 {gid} {perms}"
                added_fs += 1
            out_fs.append(line)

            ckey = fc_key(rel)
            found = fc_lines.get(ckey)
            if found is not None:
                raw, ctx = found
                out_fc.append(f"{raw} {ctx}")
                continue
            ctx = None
            folder, _, base = ckey.rpartition("/")
            best_ctx, best_ratio = None, 0.0
            for other_base, other_ctx in dir_ctx.get(folder, []):
                ratio = SequenceMatcher(None, base.lower(), other_base.lower()).ratio()
                if ratio > best_ratio:
                    best_ctx, best_ratio = other_ctx, ratio
            if best_ctx and best_ratio >= 0.6:
                ctx = best_ctx
            else:
                probe = ckey
                while True:
                    probe = probe.rsplit("/", 1)[0] or "/"
                    if probe in fc_lines:
                        ctx = fc_lines[probe][1]
                        break
                    if probe == "/":
                        break
            ctx = ctx or default_ctx
            added_fc += 1
            out_fc.append(f"{escape_fc(ckey)} {ctx}")

        # Android mkfs.erofs requires the filesystem root entry ("/"), even
        # when the tree's own root is emitted under the mount-point prefix.
        if not any(line.split()[0] == "/" for line in out_fs):
            root_line = fs_lines.get("/") or (f"/ 0 {2000 if prefix else 0} 0755")
            out_fs.insert(0, root_line)

        ensure_dir(work_dir)
        merged_fs = work_dir / "erofs_fs_config"
        merged_fc = work_dir / "erofs_file_contexts"
        merged_fs.write_text("\n".join(out_fs) + "\n", encoding="utf-8")
        merged_fc.write_text("\n".join(out_fc) + "\n", encoding="utf-8")
        log.info(
            "EROFS config merged: %d fs_config entries (+%d), %d file_contexts (+%d)",
            len(out_fs), added_fs, len(out_fc), added_fc,
        )
        return merged_fs, merged_fc

    def repack_partition(
        self,
        source_dir: str | Path,
        output_image: str | Path,
        fs: str = "erofs",
        mount_point: str = "",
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
                try:
                    self.binaries.ensure_tool("mkfs.erofs")
                except Exception as exc:  # noqa: BLE001 - offline/manifest errors
                    log.warning("Could not download mkfs.erofs: %s", exc)
                tool = self.binaries.resolve("mkfs.erofs")
            if not tool.exists:
                raise RuntimeError("mkfs.erofs not found. Add it in Settings > Binaries.")
            root, fs_config, file_contexts, detected_mount = self._erofs_layout(src)
            mount = mount_point or detected_mount or "/"
            fs_config, file_contexts = self._merge_erofs_config(
                root, fs_config, file_contexts, mount, out_img.parent
            )
            cmd = [tool.path, "-z", compression]
            if label:
                cmd += ["-L", label]
            if mount and mount != "/":
                cmd += [f"--mount-point={mount}"]
            if fs_config is not None:
                cmd += [f"--fs-config-file={fs_config}"]
            if file_contexts is not None:
                cmd += [f"--file-contexts={file_contexts}"]
            cmd += extra_args
            cmd += [out_img, root]
            log.info("Building EROFS image: %s", " ".join(str(x) for x in cmd))
            run_cmd(cmd)
            return {
                "fs": "erofs",
                "output": str(out_img),
                "source": str(root),
                "mount_point": mount,
                "fs_config": str(fs_config) if fs_config else "",
                "file_contexts": str(file_contexts) if file_contexts else "",
            }

        if fs == "ext4":
            # Resolve via BinaryManager (binaries/<plataforma>/ ou PATH), com
            # tentativa de download do manifesto quando ausente.
            make_ext4fs = self.binaries.resolve("make_ext4fs")
            if not make_ext4fs.exists:
                self.binaries.ensure_tool("make_ext4fs")
                make_ext4fs = self.binaries.resolve("make_ext4fs")
            mke2fs = self.binaries.resolve("mke2fs")
            mkfs_path = make_ext4fs.path if make_ext4fs.exists else (mke2fs.path if mke2fs.exists else None)
            if not mkfs_path:
                raise RuntimeError(
                    "Nenhum criador EXT4 encontrado (make_ext4fs/mke2fs). "
                    "Baixe em Configurações > Gerenciar Binários ou use repack EROFS."
                )
            # Simple mke2fs+populate path is distro-dependent; keep a clear, explicit command.
            if Path(mkfs_path).name.startswith("make_ext4fs"):
                cmd = [mkfs_path, "-L", label or src.name, "-a", mount_point, str(out_img), str(src)]
                run_cmd(cmd)
                return {"fs": "ext4", "output": str(out_img)}
            raise RuntimeError(
                "mke2fs was found but automatic populate is not wired for this host. Use make_ext4fs or repack on Linux with a supported tool."
            )

        if fs == "f2fs":
            mkfs_tool = self.binaries.resolve("mkfs.f2fs")
            sload_tool = self.binaries.resolve("sload.f2fs")
            if not mkfs_tool.exists:
                self.binaries.ensure_tool("mkfs.f2fs")
                mkfs_tool = self.binaries.resolve("mkfs.f2fs")
            if not sload_tool.exists:
                self.binaries.ensure_tool("sload.f2fs")
                sload_tool = self.binaries.resolve("sload.f2fs")
            mkfs = str(mkfs_tool.path) if mkfs_tool.exists and mkfs_tool.path else shutil.which("mkfs.f2fs")
            sload = str(sload_tool.path) if sload_tool.exists and sload_tool.path else shutil.which("sload.f2fs")
            if not mkfs or not sload:
                raise RuntimeError(
                    "mkfs.f2fs/sload.f2fs não encontrados. Baixe em Configurações > Gerenciar Binários ou instale f2fs-tools."
                )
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
