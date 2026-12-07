from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional

from .binary_manager import BinaryManager
from .logger import get_logger
from .utils import ensure_dir, run_cmd

log = get_logger()


class SuperManager:
    def __init__(self, binaries: Optional[BinaryManager] = None):
        self.binaries = binaries or BinaryManager()

    def inspect(self, super_image: str | Path) -> Dict[str, object]:
        """Inspect super.img using lpdump. Returns structured info for the UI."""
        img = Path(super_image)
        if not img.exists():
            raise FileNotFoundError(f"super image not found: {img}")
        lpdump = self.binaries.resolve("lpdump")
        if not lpdump.exists:
            # Fallback: basic info only
            size = img.stat().st_size
            return {
                "image": str(img),
                "size": size,
                "error": "lpdump not found; showing basic file info only.",
                "partitions": [],
                "groups": [],
                "metadata": {},
            }

        # Try JSON first
        proc = run_cmd([lpdump.path, "--json", img], check=False)
        if proc.returncode == 0 and proc.stdout.strip().startswith("{"):
            try:
                data = json.loads(proc.stdout)
                return self._normalize_lpdump_json(data, img)
            except Exception as e:
                log.warning("Failed to parse lpdump JSON: %s", e)

        # Fallback to text
        proc = run_cmd([lpdump.path, img], check=False)
        if proc.returncode != 0:
            raise RuntimeError(f"lpdump failed: {proc.stdout}")
        return self._parse_lpdump_text(proc.stdout, img)

    def _normalize_lpdump_json(self, data: Dict, img: Path) -> Dict[str, object]:
        partitions = []
        groups = []
        block_devices = data.get("block_devices", []) or data.get("blockDevices", [])
        for p in data.get("partitions", []):
            partitions.append({
                "name": p.get("name"),
                "group": p.get("group_name") or p.get("group"),
                "size": p.get("size"),
                "size_bytes": p.get("size"),
                "readonly": bool(p.get("attributes", 0) & 1) if isinstance(p.get("attributes"), int) else p.get("readonly", True),
            })
        for g in data.get("groups", []):
            groups.append({
                "name": g.get("name"),
                "maximum_size": g.get("maximum_size") or g.get("maximumSize"),
                "flags": g.get("flags"),
            })
        super_size = None
        if block_devices:
            super_size = block_devices[0].get("size")
        return {
            "image": str(img),
            "size": super_size or img.stat().st_size,
            "partitions": partitions,
            "groups": groups,
            "metadata": {"slot_count": data.get("metadata", {}).get("slot_count"), "raw": "json"},
        }

    def _parse_lpdump_text(self, text: str, img: Path) -> Dict[str, object]:
        partitions: List[Dict[str, object]] = []
        groups: List[Dict[str, object]] = []
        super_size = img.stat().st_size
        slot_count = None

        # Super device size
        m = re.search(r"Size:\s*(\d+)\b", text)
        # Better: look for Block device table size
        bd = re.search(r"Block device table:.*?Name:\s*super\s*Size:\s*(\d+)", text, re.DOTALL)
        if bd:
            super_size = int(bd.group(1))

        mslots = re.search(r"Metadata slot count:\s*(\d+)", text)
        if mslots:
            slot_count = int(mslots.group(1))

        # Groups
        for gm in re.finditer(r"Group table:.*?Name:\s*([^\n]+?)\s*Maximum size:\s*(\d+)(?:\s*Flags:\s*(\d+))?", text, re.DOTALL):
            pass
        # Simpler line-based parsing
        current_group = None
        current_part = None
        section = None
        for line in text.splitlines():
            line = line.rstrip()
            if line.startswith("Group table:") or line.strip() == "Group table:":
                section = "group"
                current_group = {}
                groups.append(current_group)
                continue
            if line.startswith("Partition table:") or line.strip() == "Partition table:":
                section = "part"
                current_part = {}
                partitions.append(current_part)
                continue
            if line.startswith("Block device table:") or line.strip() == "Block device table:":
                section = "block"
                continue

            m = re.match(r"\s*Name:\s*(.+)", line)
            if m:
                val = m.group(1).strip()
                if section == "part" and current_part is not None:
                    current_part["name"] = val
                elif section == "group" and current_group is not None:
                    current_group["name"] = val
                continue
            m = re.match(r"\s*Group:\s*(.+)", line)
            if m and current_part is not None:
                current_part["group"] = m.group(1).strip()
                continue
            m = re.match(r"\s*Size:\s*(\d+)", line)
            if m:
                val = int(m.group(1))
                if section == "part" and current_part is not None:
                    current_part["size"] = val
                    current_part["size_bytes"] = val
                elif section == "block":
                    # first block size is super
                    if super_size == img.stat().st_size:
                        super_size = val
                continue
            m = re.match(r"\s*Maximum size:\s*(\d+)", line)
            if m and current_group is not None:
                current_group["maximum_size"] = int(m.group(1))
                continue
            m = re.match(r"\s*Flags:\s*(\d+)", line)
            if m and current_group is not None:
                current_group["flags"] = int(m.group(1))
                continue
            m = re.match(r"\s*Attributes:\s*(.*)", line)
            if m and current_part is not None:
                current_part["attributes"] = m.group(1).strip()
                current_part["readonly"] = "readonly" in m.group(1).lower()
                continue

        # cleanup empties
        partitions = [p for p in partitions if p.get("name")]
        groups = [g for g in groups if g.get("name")]

        used = sum(int(p.get("size") or 0) for p in partitions)
        return {
            "image": str(img),
            "size": super_size,
            "used": used,
            "free_estimate": max(super_size - used, 0),
            "partitions": partitions,
            "groups": groups,
            "metadata": {"slot_count": slot_count, "raw": "text"},
        }

    def build_lpmake_command(
        self,
        output: str | Path,
        device_size: int,
        metadata_size: int = 65536,
        metadata_slots: int = 2,
        super_name: str = "super",
        groups: Optional[Dict[str, int]] = None,
        partitions: Optional[List[Dict[str, object]]] = None,
        sparse: bool = True,
    ) -> List[str]:
        """Build an lpmake command. partitions: [{name, group, image, readonly}]"""
        lpmake = self.binaries.resolve("lpmake")
        tool = str(lpmake.path) if lpmake.exists and lpmake.path else "lpmake"
        groups = groups or {"main": device_size}
        partitions = partitions or []

        cmd: List[str] = [
            tool,
            "--metadata-size", str(metadata_size),
            "--super-name", super_name,
            "--device", f"{super_name}:{device_size}",
            "--metadata-slots", str(metadata_slots),
        ]
        if sparse:
            cmd.append("--sparse")
        for gname, gsize in groups.items():
            cmd += ["--group", f"{gname}:{gsize}"]
        for p in partitions:
            name = str(p["name"])
            group = str(p.get("group") or list(groups.keys())[0])
            image = p.get("image")
            readonly = bool(p.get("readonly", True))
            img_path = Path(str(image)) if image else None
            if not img_path or not img_path.exists():
                raise FileNotFoundError(f"Partition image missing for {name}: {image}")
            size = img_path.stat().st_size
            attr = "readonly" if readonly else "none"
            cmd += ["--partition", f"{name}:{attr}:{size}:{group}"]
            cmd += ["--image", f"{name}={img_path}"]
        cmd += ["--output", str(output)]
        return cmd

    def repack(
        self,
        output: str | Path,
        device_size: int,
        groups: Dict[str, int],
        partitions: List[Dict[str, object]],
        metadata_size: int = 65536,
        metadata_slots: int = 2,
        super_name: str = "super",
    ) -> Dict[str, object]:
        cmd = self.build_lpmake_command(
            output=output,
            device_size=device_size,
            metadata_size=metadata_size,
            metadata_slots=metadata_slots,
            super_name=super_name,
            groups=groups,
            partitions=partitions,
        )
        ensure_dir(Path(output).parent)
        run_cmd(cmd)
        log.info("super.img repacked: %s", output)
        return {"output": str(output), "command": cmd, "partitions": [p.get("name") for p in partitions]}

    def estimate_free_space(self, device_size: int, partition_images: Dict[str, str]) -> Dict[str, object]:
        sizes = {name: Path(p).stat().st_size for name, p in partition_images.items() if Path(p).exists()}
        used = sum(sizes.values())
        return {
            "device_size": device_size,
            "used": used,
            "free": device_size - used,
            "fits": used <= device_size,
            "sizes": sizes,
        }
