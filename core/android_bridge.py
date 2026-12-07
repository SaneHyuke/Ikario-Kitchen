from __future__ import annotations

import os
import platform
import shutil
import subprocess
from pathlib import Path
from typing import Dict, Optional

from .logger import get_logger

log = get_logger()


def is_android() -> bool:
    # Common indicators: ANDROID_ROOT, Termux env, python build for Android.
    if os.environ.get("ANDROID_ROOT") or os.environ.get("ANDROID_DATA"):
        return True
    if "ANDROID_STORAGE" in os.environ:
        return True
    # Flet/packaged Android apps may report linux but with android-specific paths.
    if Path("/system/build.prop").exists() and platform.system().lower() == "linux":
        return True
    return platform.system().lower() == "android"


def has_root() -> bool:
    su = shutil.which("su")
    if not su:
        # common locations
        for p in ("/system/xbin/su", "/system/bin/su", "/sbin/su"):
            if Path(p).exists():
                su = p
                break
    if not su:
        return False
    try:
        proc = subprocess.run([su, "-c", "id"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=5)
        return proc.returncode == 0 and "uid=0" in (proc.stdout or "")
    except Exception:
        return False


def has_shizuku() -> bool:
    # Shizuku availability can vary; check common socket/binary hints.
    for p in ("/storage/emulated/0/Android/data/moe.shizuku.privileged.api",):
        if Path(p).exists():
            return True
    return shutil.which("shizuku") is not None


def get_storage_status() -> Dict[str, object]:
    status = {
        "is_android": is_android(),
        "has_root": False,
        "has_shizuku": False,
        "storage_readable": False,
        "storage_writable": False,
        "suggested_base": str(Path.home()),
    }
    if status["is_android"]:
        status["has_root"] = has_root()
        status["has_shizuku"] = has_shizuku()
        # Common Android shared storage path
        shared = Path("/storage/emulated/0")
        status["storage_readable"] = os.access(shared, os.R_OK) if shared.exists() else False
        status["storage_writable"] = os.access(shared, os.W_OK) if shared.exists() else False
        status["suggested_base"] = str(shared if shared.exists() else Path.home())
    else:
        status["storage_readable"] = True
        status["storage_writable"] = True
    return status


def request_android_storage_permission_note() -> str:
    """Returns a human instruction; actual permission intent is handled by platform layer."""
    return (
        "No Android, conceda 'Acesso a todos os arquivos' (MANAGE_EXTERNAL_STORAGE) "
        "nas configurações do app. Para operações privilegiadas (loop mount), use Root (su) ou Shizuku."
    )


def run_privileged(cmd: list[str], prefer: str = "su") -> subprocess.CompletedProcess:
    """Run a command with root/shizuku when available. Falls back to normal execution."""
    if is_android() and has_root() and prefer in ("su", "root"):
        full = ["su", "-c", " ".join([subprocess.list2cmdline([c]) for c in cmd])]
        return subprocess.run(full, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    if is_android() and has_shizuku() and shutil.which("shizuku"):
        full = ["shizuku", "run", *cmd]
        return subprocess.run(full, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    return subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
