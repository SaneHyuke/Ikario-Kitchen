from __future__ import annotations

import platform
from pathlib import Path

APP_NAME = "Ikario Kitchen"
APP_ID = "com.ikario.kitchen"
VERSION = "0.1.0"

# Root is the repository/app directory (where main.py lives)
ROOT_DIR = Path(__file__).resolve().parent.parent
PROJECTS_DIR = ROOT_DIR / "projects"
BINARIES_DIR = ROOT_DIR / "binaries"
PLUGINS_DIR = ROOT_DIR / "plugins"
LOCALES_DIR = ROOT_DIR / "locales"
ASSETS_DIR = ROOT_DIR / "assets"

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
    for p in (PROJECTS_DIR, BINARIES_DIR, PLUGINS_DIR, LOCALES_DIR):
        p.mkdir(parents=True, exist_ok=True)
    for key in ("windows", "linux_x64", "android_arm64"):
        (BINARIES_DIR / key).mkdir(parents=True, exist_ok=True)
