#!/usr/bin/env python3
"""Baixa/instala os binários da plataforma atual a partir de binaries/manifest.json."""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

# Allow running as `python3 scripts/fetch_binaries.py` from the repo root.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.binary_manager import BinaryManager
from core.config import ensure_app_dirs, get_platform_key


def main() -> int:
    ensure_app_dirs()
    manager = BinaryManager()
    manifest = manager.base_dir / "manifest.json"
    if not manifest.exists():
        print(f"manifest not found: {manifest}", file=sys.stderr)
        return 1

    print(f"Platform: {get_platform_key()}")
    installed = manager.install_from_manifest(manifest)
    for path in installed:
        print(f"installed: {path}")

    # Ferramentas vendorizadas (cross-platform) que não vêm de URL.
    shim = Path(__file__).resolve().parent / "shims" / "signapk"
    signapk_dest = manager.bin_dir / "signapk"
    if shim.exists() and not signapk_dest.exists() and get_platform_key() != "windows":
        shutil.copy2(shim, signapk_dest)
        manager.ensure_executable(signapk_dest)
        installed.append(signapk_dest)
        print(f"installed: {signapk_dest}")

    print("\nStatus:")
    ok = 0
    for status in manager.status_all():
        mark = "OK" if status.exists else "--"
        if status.exists:
            ok += 1
        print(f"  [{mark}] {status.name:20s} {status.source:8s} {status.path}")
    print(f"\n{ok}/{len(manager.status_all())} tools available")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
