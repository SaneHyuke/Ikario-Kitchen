from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Dict, List

from .axml import get_apk_package
from .logger import get_logger

log = get_logger()

# Prefixo do pacote -> categoria exibida na UI.
CATEGORY_PREFIXES: Dict[str, tuple] = {
    "samsung": ("com.samsung", "com.sec", "com.samsung.android"),
    "google": ("com.google", "com.android.vending", "com.android.gms", "com.android.chrome"),
    "xiaomi_miui": ("com.miui", "com.xiaomi", "miui"),
    "meta": ("com.facebook", "com.instagram", "com.whatsapp"),
    "microsoft": ("com.microsoft",),
    "amazon": ("com.amazon",),
    "sony": ("com.sony",),
}

# Small starter catalog; users can extend via JSON.
DEFAULT_CATALOG: Dict[str, List[str]] = {
    "google": [
        "com.google.android.apps.maps",
        "com.google.android.youtube",
        "com.google.android.apps.photos",
        "com.google.android.music",
        "com.google.android.videos",
    ],
    "samsung": [
        "com.samsung.android.bixby.agent",
        "com.samsung.android.visionintelligence",
        "com.samsung.android.game.gamehome",
        "com.sec.android.app.sbrowser",
    ],
    "xiaomi_miui": [
        "com.miui.analytics",
        "com.xiaomi.mipicks",
        "com.miui.msa.global",
        "com.mi.globalbrowser",
    ],
    "facebook": [
        "com.facebook.katana",
        "com.facebook.system",
        "com.facebook.appmanager",
        "com.facebook.services",
    ],
}


class Debloater:
    def __init__(self, catalog: Dict[str, List[str]] | None = None):
        self.catalog = catalog or DEFAULT_CATALOG

    def categories(self) -> List[str]:
        return sorted(self.catalog.keys())

    def entries(self, category: str) -> List[str]:
        return list(self.catalog.get(category, []))

    def load_catalog_file(self, path: str | Path) -> None:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        if isinstance(data, dict):
            self.catalog.update({k: list(v) for k, v in data.items()})

    # ---------------- varredura real ----------------
    def guess_category(self, package: str) -> str:
        low = (package or "").lower()
        for category, prefixes in CATEGORY_PREFIXES.items():
            if low.startswith(prefixes):
                return category
        return "other"

    def _fallback_package(self, apk: Path) -> str:
        for candidate in (apk.parent.name, apk.stem):
            if candidate and candidate.count(".") >= 2 and " " not in candidate:
                return candidate
        return apk.stem

    def scan_installed(self, system_root: str | Path) -> List[Dict[str, object]]:
        """Varre a árvore extraída e agrupa os APKs por nome de pacote."""
        root = Path(system_root)
        if not root.exists():
            raise FileNotFoundError(f"System root not found: {root}")
        grouped: Dict[str, Dict[str, object]] = {}
        for apk in root.rglob("*.apk"):
            try:
                package = get_apk_package(apk) or self._fallback_package(apk)
            except Exception:
                package = self._fallback_package(apk)
            entry = grouped.setdefault(
                package,
                {"package": package, "paths": [], "size": 0, "category": self.guess_category(package)},
            )
            entry["paths"].append(str(apk))  # type: ignore[union-attr]
            try:
                entry["size"] = int(entry["size"]) + apk.stat().st_size  # type: ignore[arg-type]
            except OSError:
                pass
        log.info("Debloater scan: %d packages em %s", len(grouped), root)
        return [grouped[key] for key in sorted(grouped)]

    def scan_installed_map(self, system_root: str | Path) -> Dict[str, Dict[str, object]]:
        return {str(e["package"]): e for e in self.scan_installed(system_root)}

    def find_app_paths(self, system_root: str | Path, package_name: str) -> List[Path]:
        root = Path(system_root)
        matches = []
        for pattern in (f"**/{package_name}", f"**/{package_name}.apk"):
            for p in root.glob(pattern):
                matches.append(p)
        # Also common layouts: app/PackageName/PackageName.apk
        for p in root.rglob("*.apk"):
            if package_name.lower() in p.name.lower() and p not in matches:
                matches.append(p)
        return sorted(set(matches))

    def remove_packages(self, system_root: str | Path, packages: List[str], backup_dir: str | Path | None = None) -> Dict[str, object]:
        """Remove os pacotes selecionados usando o scan real da árvore.

        Faz backup da pasta do app (ou do APK) preservando o caminho relativo.
        """
        root = Path(system_root)
        scan = self.scan_installed_map(root)
        removed: List[str] = []
        not_found: List[str] = []
        backed_up: List[str] = []
        bdir = Path(backup_dir) if backup_dir else None
        if bdir:
            bdir.mkdir(parents=True, exist_ok=True)

        for package in packages:
            entry = scan.get(package)
            if not entry:
                not_found.append(package)
                continue
            for apk_path in entry.get("paths", []):  # type: ignore[union-attr]
                apk = Path(str(apk_path))
                if not apk.exists():
                    continue
                target = self._target_for_apk(apk)
                if bdir:
                    try:
                        relative = target.relative_to(root)
                    except ValueError:
                        relative = Path(target.name)
                    dest = bdir / relative
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    if target.is_dir():
                        shutil.copytree(target, dest, dirs_exist_ok=True)
                    else:
                        shutil.copy2(target, dest)
                    backed_up.append(str(dest))
                try:
                    if target.is_dir():
                        shutil.rmtree(target)
                    else:
                        target.unlink(missing_ok=True)
                    removed.append(str(target))
                    log.info("Removed: %s", target)
                except Exception as exc:
                    log.error("Failed to remove %s: %s", target, exc)

        return {"removed": removed, "not_found": not_found, "backed_up": backed_up}

    def _target_for_apk(self, apk: Path) -> Path:
        """Pasta do app quando o APK é o único da pasta; senão o próprio APK."""
        parent = apk.parent
        try:
            siblings = [p for p in parent.glob("*.apk")]
        except OSError:
            siblings = [apk]
        if len(siblings) <= 1:
            return parent
        return apk
