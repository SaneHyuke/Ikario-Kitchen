from __future__ import annotations

import json
import shutil
from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional

from .config import PROJECTS_DIR, ensure_app_dirs
from .logger import get_logger

log = get_logger()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Project:
    name: str
    path: str
    created_at: str
    updated_at: str
    source_file: Optional[str] = None
    notes: str = ""

    @property
    def dir(self) -> Path:
        return Path(self.path)

    @property
    def input_dir(self) -> Path:
        return self.dir / "input"

    @property
    def work_dir(self) -> Path:
        return self.dir / "work"

    @property
    def output_dir(self) -> Path:
        return self.dir / "output"

    @property
    def backup_dir(self) -> Path:
        return self.dir / "backup"

    @property
    def meta_file(self) -> Path:
        return self.dir / "project.json"


class ProjectManager:
    def __init__(self, base_dir: Path = PROJECTS_DIR):
        ensure_app_dirs()
        self.base_dir = base_dir
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _sanitize_name(self, name: str) -> str:
        safe = "".join(c for c in name.strip() if c.isalnum() or c in ("-", "_", ".")).strip(".")
        if not safe:
            raise ValueError("Project name is empty or invalid")
        return safe

    def list_projects(self) -> List[Project]:
        projects: List[Project] = []
        for child in sorted(self.base_dir.iterdir()):
            meta = child / "project.json"
            if child.is_dir() and meta.exists():
                try:
                    projects.append(self.load_project(child.name))
                except Exception as e:
                    log.warning("Skipping invalid project %s: %s", child, e)
        return projects

    def create_project(self, name: str, source_file: Optional[str] = None) -> Project:
        safe = self._sanitize_name(name)
        pdir = self.base_dir / safe
        if pdir.exists():
            raise FileExistsError(f"Project already exists: {safe}")
        (pdir / "input").mkdir(parents=True, exist_ok=True)
        (pdir / "work").mkdir(parents=True, exist_ok=True)
        (pdir / "output").mkdir(parents=True, exist_ok=True)
        (pdir / "backup").mkdir(parents=True, exist_ok=True)
        now = _utc_now()
        project = Project(
            name=safe,
            path=str(pdir),
            created_at=now,
            updated_at=now,
            source_file=source_file,
        )
        self.save_project(project)
        log.info("Project created: %s", safe)
        return project

    def load_project(self, name: str) -> Project:
        safe = self._sanitize_name(name)
        meta = self.base_dir / safe / "project.json"
        if not meta.exists():
            raise FileNotFoundError(f"Project not found: {safe}")
        data = json.loads(meta.read_text(encoding="utf-8"))
        return Project(**data)

    def save_project(self, project: Project) -> None:
        project.updated_at = _utc_now()
        project.meta_file.write_text(json.dumps(asdict(project), indent=2, ensure_ascii=False), encoding="utf-8")

    def delete_project(self, name: str) -> None:
        safe = self._sanitize_name(name)
        pdir = self.base_dir / safe
        if not pdir.exists():
            raise FileNotFoundError(f"Project not found: {safe}")
        shutil.rmtree(pdir)
        log.info("Project deleted: %s", safe)

    def clean_project(self, name: str, keep_input: bool = True) -> Project:
        project = self.load_project(name)
        for target in [project.work_dir, project.output_dir]:
            if target.exists():
                shutil.rmtree(target)
            target.mkdir(parents=True, exist_ok=True)
        if not keep_input and project.input_dir.exists():
            shutil.rmtree(project.input_dir)
            project.input_dir.mkdir(parents=True, exist_ok=True)
        self.save_project(project)
        log.info("Project cleaned: %s (keep_input=%s)", name, keep_input)
        return project

    def import_input(self, name: str, source: str) -> Path:
        project = self.load_project(name)
        src = Path(source)
        if not src.exists():
            raise FileNotFoundError(f"Input file not found: {src}")
        dest = project.input_dir / src.name
        if src.resolve() != dest.resolve():
            shutil.copy2(src, dest)
        project.source_file = str(dest)
        self.save_project(project)
        log.info("Imported input into %s: %s", name, dest.name)
        return dest
