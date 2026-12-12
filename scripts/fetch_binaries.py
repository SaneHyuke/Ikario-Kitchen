#!/usr/bin/env python3
"""Baixa/instala os binários de uma plataforma a partir de binaries/manifest.json.

Uso:
    python3 scripts/fetch_binaries.py                      # plataforma atual
    python3 scripts/fetch_binaries.py --platform android_arm64
    python3 scripts/fetch_binaries.py --only avbtool,magiskboot
    python3 scripts/fetch_binaries.py --force              # rebaixa mesmo se existir
    python3 scripts/fetch_binaries.py --check              # só status (exit 1 se faltar algo)
"""
from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

# Allow running as `python3 scripts/fetch_binaries.py` from the repo root.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.binary_manager import PLATFORMS, BinaryManager
from core.config import ensure_app_dirs


def _install_shim(manager: BinaryManager) -> bool:
    """Ferramenta vendorizada (cross-platform) que não vem de URL: shim signapk."""
    if manager.platform_key == "windows":
        return False
    shim = Path(__file__).resolve().parent / "shims" / "signapk"
    dest = manager.bin_dir / "signapk"
    if shim.exists() and not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(shim, dest)
        manager.ensure_executable(dest)
        print(f"installed (shim): {dest}")
        return True
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Download UKA-Kitchen external binaries from binaries/manifest.json")
    parser.add_argument("--platform", choices=list(PLATFORMS), default=None,
                        help="plataforma alvo (padrão: plataforma atual)")
    parser.add_argument("--only", default=None,
                        help="lista separada por vírgulas de ferramentas para baixar")
    parser.add_argument("--force", action="store_true", help="rebaixa ferramentas já presentes")
    parser.add_argument("--check", action="store_true", help="apenas mostra o status e sai (exit 1 se faltar ferramenta)")
    args = parser.parse_args(argv)

    ensure_app_dirs()
    manager = BinaryManager(platform_key=args.platform)
    manifest = manager.manifest_path()
    if not manifest.exists():
        print(f"manifest não encontrado: {manifest}", file=sys.stderr)
        return 1

    print(f"Platform: {manager.platform_key}")
    print(f"Manifest: {manifest}")

    if not args.check:
        only = [s.strip() for s in args.only.split(",") if s.strip()] if args.only else None
        installed = manager.install_from_manifest(
            manifest, only=only, force=args.force,
            on_progress=lambda name, done, total: print(
                f"  {name}: {done // (1024 * 1024)}" + (f"/{total // (1024 * 1024)} MB" if total else " MB"),
                end="\r", flush=True,
            ),
        )
        print()
        for path in installed:
            print(f"installed: {path}")
        _install_shim(manager)

    print("\nStatus:")
    ok = 0
    for status in manager.status_all():
        mark = "OK" if status.exists else "--"
        if status.exists:
            ok += 1
        extra = ""
        if not status.exists and manager.download_available(status.name):
            extra = " (download disponível)"
        print(f"  [{mark}] {status.name:20s} {status.source:8s} {status.path}{extra}")
    total = len(manager.status_all())
    print(f"\n{ok}/{total} tools available")
    if args.check and ok < total:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
