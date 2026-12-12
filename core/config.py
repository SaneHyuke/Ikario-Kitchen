from __future__ import annotations

import os
import platform
from pathlib import Path

APP_NAME = "UKA Kitchen"
APP_ID = "com.uka.kitchen"
from datetime import date

# Year-based version: v26 in 2026, v27 in 2027, ...
YEAR = date.today().year
VERSION = str(YEAR % 100)

# Root is the repository/app directory (where main.py lives)
ROOT_DIR = Path(__file__).resolve().parent.parent

def _is_writable(path: Path) -> bool:
    try:
        test = path / ".uka_write_test"
        path.mkdir(parents=True, exist_ok=True)
        test.write_text("ok", encoding="utf-8")
        test.unlink(missing_ok=True)
        return True
    except Exception:
        return False

# When installed system-wide (/opt), use a per-user data dir for writable content.
if _is_writable(ROOT_DIR):
    DATA_DIR = ROOT_DIR
else:
    _xdg = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share")))
    DATA_DIR = _xdg / "UKAKitchen"
    # Migração: instalações feitas com o nome antigo continuam usando a pasta
    # anterior (projetos/binários já baixados) até o usuário migrar manualmente.
    _legacy = _xdg / "IkarioKitchen"
    if _legacy.is_dir() and not DATA_DIR.exists():
        DATA_DIR = _legacy

PROJECTS_DIR = DATA_DIR / "projects"
BINARIES_DIR = DATA_DIR / "binaries"
PLUGINS_DIR = DATA_DIR / "plugins"
USER_PROFILES_DIR = DATA_DIR / "profiles"
# Read-only resources stay with the app bundle when present
LOCALES_DIR = ROOT_DIR / "locales" if (ROOT_DIR / "locales").exists() else DATA_DIR / "locales"
ASSETS_DIR = ROOT_DIR / "assets" if (ROOT_DIR / "assets").exists() else DATA_DIR / "assets"
BUILTIN_PROFILES_DIR = ASSETS_DIR / "profiles"

SUPPORTED_IMAGE_FS = ("ext4", "erofs", "f2fs")
PARTITIONS_COMMON = (
    "system",
    "system_ext",
    "product",
    "vendor",
    "odm",
    "boot",
    "init_boot",
    "vendor_boot",
    "recovery",
    "super",
)
INPUT_EXTENSIONS = (".zip", ".tar", ".tar.md5", ".ozip", ".bin", ".img")


def get_platform_key() -> str:
    """Return the binary folder key for the current host."""
    sys = platform.system().lower()
    machine = platform.machine().lower()
    if sys == "windows":
        return "windows"
    if sys == "linux":
        if "aarch64" in machine or "arm64" in machine:
            # Running on Linux ARM64 (e.g., Termux/proot) uses android_arm64 binaries.
            return "android_arm64"
        return "linux_x64"
    if sys == "android":
        return "android_arm64"
    # Fallback: try to detect Android-like environments
    if "android" in machine:
        return "android_arm64"
    return "linux_x64"


def platform_bin_dir() -> Path:
    return BINARIES_DIR / get_platform_key()


def ensure_app_dirs() -> None:
    for p in (PROJECTS_DIR, BINARIES_DIR, PLUGINS_DIR, USER_PROFILES_DIR):
        p.mkdir(parents=True, exist_ok=True)
    # LOCALES_DIR/ASSETS_DIR may be read-only (system install)
    for p in (LOCALES_DIR, ASSETS_DIR):
        try:
            p.mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
    for key in ("windows", "linux_x64", "android_arm64"):
        (BINARIES_DIR / key).mkdir(parents=True, exist_ok=True)
        # also ensure bundled bin dir structure is not required; ignore errors
        try:
            (ROOT_DIR / "binaries" / key).mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
