from __future__ import annotations

from pathlib import Path
from typing import Iterable, Tuple

from .logger import get_logger

log = get_logger()


def read_contexts(path: str | Path) -> list[str]:
    p = Path(path)
    if not p.exists():
        return []
    return p.read_text(encoding="utf-8", errors="ignore").splitlines()


def write_contexts(path: str | Path, lines: Iterable[str]) -> Path:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def merge_context_entries(existing: list[str], new_entries: list[str]) -> list[str]:
    seen = set(existing)
    out = list(existing)
    for line in new_entries:
        if line not in seen:
            out.append(line)
            seen.add(line)
    return out


def backup_contexts(files: Iterable[str | Path]) -> list[str]:
    backups = []
    for f in files:
        p = Path(f)
        if p.exists():
            b = p.with_suffix(p.suffix + ".bak")
            if not b.exists():
                b.write_text(p.read_text(encoding="utf-8", errors="ignore"), encoding="utf-8")
            backups.append(str(b))
    if backups:
        log.info("SELinux contexts backed up: %d files", len(backups))
    return backups
