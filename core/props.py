from __future__ import annotations

from pathlib import Path
from typing import Dict


def read_build_prop(path: str | Path) -> Dict[str, str]:
    p = Path(path)
    props: Dict[str, str] = {}
    if not p.exists():
        raise FileNotFoundError(f"build.prop not found: {p}")
    for line in p.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        props[key.strip()] = value.strip()
    return props


def write_build_prop(path: str | Path, updates: Dict[str, str], create_backup: bool = True) -> Path:
    p = Path(path)
    if not p.exists():
        raise FileNotFoundError(f"build.prop not found: {p}")
    original = p.read_text(encoding="utf-8", errors="ignore").splitlines()
    seen = set()
    out = []
    for line in original:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.split("=", 1)[0].strip()
            if key in updates:
                out.append(f"{key}={updates[key]}")
                seen.add(key)
                continue
        out.append(line)
    for key, value in updates.items():
        if key not in seen:
            out.append(f"{key}={value}")
    if create_backup:
        backup = p.with_suffix(p.suffix + ".bak")
        if not backup.exists():
            backup.write_text("\n".join(original) + "\n", encoding="utf-8")
    p.write_text("\n".join(out) + "\n", encoding="utf-8")
    return p
