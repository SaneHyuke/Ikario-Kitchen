from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Dict, List

from .logger import get_logger

log = get_logger()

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
        root = Path(system_root)
        removed = []
        not_found = []
        backed_up = []
        bdir = Path(backup_dir) if backup_dir else None
        if bdir:
            bdir.mkdir(parents=True, exist_ok=True)

        for pkg in packages:
            matches = self.find_app_paths(root, pkg)
            if not matches:
                not_found.append(pkg)
                continue
            for path in matches:
                if bdir:
                    dest = bdir / path.relative_to(root) if root in path.parents else bdir / path.name
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    if path.is_dir():
                        shutil.copytree(path, dest, dirs_exist_ok=True)
                    else:
                        shutil.copy2(path, dest)
                    backed_up.append(str(dest))
                if path.is_dir():
                    shutil.rmtree(path)
                else:
                    path.unlink(missing_ok=True)
                removed.append(str(path))
                log.info("Removed: %s", path)

        return {"removed": removed, "not_found": not_found, "backed_up": backed_up}
