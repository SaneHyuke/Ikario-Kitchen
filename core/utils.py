from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import List, Optional, Sequence, Union

from .logger import get_logger

log = get_logger()

Cmd = Sequence[Union[str, Path]]


def run_cmd(
    cmd: Cmd,
    cwd: Optional[Path] = None,
    timeout: Optional[int] = None,
    check: bool = True,
    env: Optional[dict] = None,
) -> subprocess.CompletedProcess:
    cmd_list = [str(c) for c in cmd]
    pretty = " ".join(cmd_list)
    log.info("$ %s", pretty)
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    proc = subprocess.run(
        cmd_list,
        cwd=str(cwd) if cwd else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=timeout,
        env=merged_env,
    )
    if proc.stdout:
        for line in proc.stdout.splitlines():
            log.debug(line)
    if check and proc.returncode != 0:
        raise RuntimeError(f"Command failed ({proc.returncode}): {pretty}\n{proc.stdout}")
    return proc


def which_any(*names: str) -> Optional[str]:
    for n in names:
        p = shutil.which(n)
        if p:
            return p
    return None


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path


def safe_copy(src: Path, dest: Path) -> Path:
    ensure_dir(dest.parent)
    shutil.copy2(src, dest)
    return dest
