"""Shared Qt application state: core managers + UI signals (no Flet)."""
from __future__ import annotations

import logging
from collections import deque
from pathlib import Path
from typing import Deque, Dict, List, Optional

from PySide6.QtCore import QObject, Signal

from core import samsung_csc
from core.android_bridge import get_storage_status, request_android_storage_permission_note
from core.avb import AvbManager
from core.binary_manager import BinaryManager
from core.boot import BootManager
from core.builder import Builder
from core.debloater import Debloater
from core.device_profiles import DeviceProfileManager
from core.extractor import Extractor
from core.i18n import I18n
from core.logger import get_logger, setup_logger
from core.partition import PartitionManager
from core.patching import PatchingManager
from core.plugins import PluginManager
from core.project_manager import Project, ProjectManager
from core.super_manager import SuperManager

LEVELS = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARN": logging.WARNING,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
}


class QtAppState(QObject):
    """Single access point for the core managers and the Qt interface state."""

    log_added = Signal(str)
    toast_requested = Signal(str)
    status_changed = Signal(str)
    progress_changed = Signal(float)
    projects_changed = Signal()
    project_changed = Signal(object)
    locale_changed = Signal(str)
    binaries_changed = Signal()

    def __init__(self, locale: str = "pt_BR", parent: Optional[QObject] = None):
        super().__init__(parent)
        self.i18n = I18n(locale)

        # Core managers (the engine in core/ is reused unchanged).
        self.project_manager = ProjectManager()
        self.binaries = BinaryManager()
        self.extractor = Extractor(self.binaries)
        self.partitions = PartitionManager(self.binaries)
        self.boot = BootManager(self.binaries)
        self.debloater = Debloater()
        self.samsung_csc = samsung_csc
        self.patching = PatchingManager(self.binaries)
        self.builder = Builder(self.binaries)
        self.super_manager = SuperManager(self.binaries)
        self.avb = AvbManager(self.binaries)
        self.device_profiles = DeviceProfileManager()
        self.plugins = PluginManager()

        # Interface state.
        self.projects: List[Project] = []
        self.current_project: Optional[Project] = None
        self.current_view: str = "start"
        self.logs: Deque[str] = deque(maxlen=5000)
        self.unread_logs: int = 0
        self.progress: float = 0.0
        self.status_text: str = "Pronto."
        self.selected_partition: str = ""
        self.slot: str = "auto"

        # Options shared by the "Extract ROM" flows.
        self.extract_options: Dict[str, bool] = {
            "keep_super": False,
            "keep_samsung_tar": False,
            "verify_md5": True,
            "unpack_only": False,
        }

        self.logger = setup_logger(listener=self._on_log)
        self.core_log = get_logger()

    # ---------------- i18n ----------------
    def t(self, key: str, **kwargs) -> str:
        return self.i18n.t(key, **kwargs)

    def set_locale(self, locale: str) -> None:
        if not locale:
            return
        self.i18n.load(locale)
        self.locale_changed.emit(locale)

    # ---------------- logging ----------------
    def _on_log(self, line: str) -> None:
        # Called from any thread: the deque append is atomic and the signal
        # delivery is queued by Qt when the receiver lives in the UI thread.
        self.logs.append(line)
        if self.unread_logs < 99:
            self.unread_logs += 1
        self.log_added.emit(line)

    def mark_logs_read(self) -> None:
        self.unread_logs = 0

    def log_line(self, line: str, level: int = logging.INFO) -> None:
        self.logger.log(level, line)

    def log(self, line: str, level: int = logging.INFO) -> None:
        self.log_line(line, level)

    # ---------------- status / progress ----------------
    def set_status(self, message: str) -> None:
        self.status_text = message
        self.status_changed.emit(message)
        self.log_line(message)

    def set_progress(self, value: float) -> None:
        try:
            self.progress = max(0.0, min(1.0, float(value)))
        except (TypeError, ValueError):
            self.progress = 0.0
        self.progress_changed.emit(self.progress)

    def toast(self, message: str) -> None:
        self.toast_requested.emit(str(message))

    # ---------------- projects ----------------
    def refresh_projects(self) -> List[Project]:
        self.projects = self.project_manager.list_projects()
        names = [p.name for p in self.projects]
        if self.current_project and self.current_project.name in names:
            self.current_project = self.project_manager.load_project(self.current_project.name)
        elif names:
            try:
                self.current_project = self.project_manager.load_project(names[0])
            except Exception as exc:
                self.log_line(f"Falha ao carregar projeto {names[0]}: {exc}", logging.WARNING)
                self.current_project = None
        else:
            self.current_project = None
        self.projects_changed.emit()
        self.project_changed.emit(self.current_project)
        return self.projects

    def load_project(self, name: str) -> Optional[Project]:
        try:
            self.current_project = self.project_manager.load_project(name)
            self.project_changed.emit(self.current_project)
            self.set_status(f"{self.t('header.project')}: {name}")
            return self.current_project
        except Exception as exc:
            self.toast(str(exc))
            self.log_line(str(exc), logging.ERROR)
            return None

    def create_project(self, name: str, source_file: Optional[str] = None) -> Project:
        project = self.project_manager.create_project(name, source_file)
        self.current_project = project
        self.refresh_projects()
        self.logger.info(f"[OK] Projeto {project.name} criado")
        return project

    def delete_project(self, name: str) -> None:
        self.project_manager.delete_project(name)
        if self.current_project and self.current_project.name == name:
            self.current_project = None
        self.refresh_projects()
        self.logger.info(f"[OK] Projeto {name} excluído")

    def select_project(self, name: str) -> Optional[Project]:
        return self.load_project(name)

    def clean_project(self, name: str, keep_input: bool = True) -> Project:
        project = self.project_manager.clean_project(name, keep_input=keep_input)
        self.current_project = project
        self.projects_changed.emit()
        self.project_changed.emit(project)
        return project

    def project_path(self, *parts: str) -> str:
        if not self.current_project:
            return ""
        return str(self.current_project.dir.joinpath(*parts))

    # ---------------- environment helpers ----------------
    def storage_status(self) -> Dict[str, object]:
        return get_storage_status()

    def storage_note(self) -> str:
        status = self.storage_status()
        if status.get("is_android"):
            return request_android_storage_permission_note()
        return self.t("settings.desktop_storage_note")

    def binary_counts(self) -> tuple[int, int]:
        statuses = self.binaries.status_all()
        return sum(1 for s in statuses if s.exists), len(statuses)

    def plugin_metas(self):
        try:
            return self.plugins.discover()
        except Exception as exc:
            self.log_line(f"Falha ao descobrir plugins: {exc}", logging.WARNING)
            return []

    def input_exists(self) -> bool:
        return bool(self.current_project and Path(self.current_project.input_dir).exists())
