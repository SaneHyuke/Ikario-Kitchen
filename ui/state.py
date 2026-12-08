"""Estado compartilhado da aplicação (core + UI)."""
from __future__ import annotations

import logging
from collections import deque
from pathlib import Path
from typing import Callable, Deque, Dict, List, Optional

import flet as ft

from ui.theme import SURFACE_CONTAINER_HIGH, TEXT

from core import samsung_csc
from core.android_bridge import get_storage_status, request_android_storage_permission_note
from core.binary_manager import BinaryManager
from core.boot import BootManager
from core.builder import Builder
from core.debloater import Debloater
from core.extractor import Extractor
from core.i18n import I18n
from core.logger import get_logger, setup_logger
from core.partition import PartitionManager
from core.patching import PatchingManager
from core.plugins import PluginManager
from core.project_manager import Project, ProjectManager
from core.super_manager import SuperManager

LogListener = Callable[[str], None]


class AppState:
    """Ponto único de acesso aos managers do core e ao estado da interface."""

    def __init__(self, page: Optional[ft.Page] = None, locale: str = "pt_BR"):
        self.page = page
        self.i18n = I18n(locale)

        # Managers do core
        self.project_manager = ProjectManager()
        self.binaries = BinaryManager()
        self.extractor = Extractor(self.binaries)
        self.partitions = PartitionManager(self.binaries)
        self.boot = BootManager(self.binaries)
        self.debloater = Debloater()
        self.samsung_csc = samsung_csc  # módulo com load_cscfeature/apply_presets/list_presets
        self.patching = PatchingManager(self.binaries)
        self.builder = Builder(self.binaries)
        self.super_manager = SuperManager(self.binaries)
        self.plugins = PluginManager()

        # Estado da interface
        self.projects: List[Project] = []
        self.current_project: Optional[Project] = None
        self.current_view: str = "dashboard"
        self.logs: Deque[str] = deque(maxlen=2000)
        self.unread_logs: int = 0
        self.progress: float = 0.0
        self.status_text: str = "Pronto."

        # Ganchos preenchidos pelo app.py
        self.pickers: Dict[str, ft.FilePicker] = {}
        self.status_control: Optional[ft.Text] = None
        self.progress_control: Optional[ft.ProgressBar] = None
        self.rebuild_view: Callable[[], None] = lambda: None
        self.change_locale: Callable[[str], None] = lambda _: None
        self.navigate: Callable[[str], None] = lambda _key: None
        self.project_changed: Callable[[], None] = lambda: None

        # Referências dos controles que mostram a lista de projetos (header/inspector).
        self.header_project_selector: Optional[ft.Dropdown] = None
        self.inspector: Optional[object] = None

        # Opções do painel "Extract ROM" (compartilhadas com outras views).
        self.extract_options: Dict[str, bool] = {
            "keep_super": False,
            "keep_samsung_tar": False,
            "verify_md5": True,
            "unpack_only": False,
        }

        self._log_listeners: List[LogListener] = []
        self.logger = setup_logger(listener=self._on_log)
        self.log = get_logger()

    # ---------------- i18n ----------------
    def t(self, key: str, **kwargs) -> str:
        return self.i18n.t(key, **kwargs)

    # ---------------- logging ----------------
    def add_log_listener(self, listener: LogListener) -> None:
        if listener not in self._log_listeners:
            self._log_listeners.append(listener)

    def remove_log_listener(self, listener: LogListener) -> None:
        if listener in self._log_listeners:
            self._log_listeners.remove(listener)

    def _on_log(self, line: str) -> None:
        self.logs.append(line)
        if self.unread_logs < 99:
            self.unread_logs += 1
        for listener in list(self._log_listeners):
            try:
                listener(line)
            except Exception:
                pass

    def mark_logs_read(self) -> None:
        """Zera o contador de logs não lidos exibido no badge do header."""
        self.unread_logs = 0

    def log_line(self, line: str, level: int = logging.INFO) -> None:
        """Registra uma linha no console de log (via logger do core)."""
        self.logger.log(level, line)

    # Alias curto usado pelas views.
    def log(self, line: str, level: int = logging.INFO) -> None:
        self.log_line(line, level)

    # ---------------- status / progresso ----------------
    def set_status(self, message: str) -> None:
        self.status_text = message
        if self.status_control is not None:
            try:
                self.status_control.value = message
            except Exception:
                pass
        self.log_line(message)
        self.safe_update()

    def set_progress(self, value: float) -> None:
        try:
            self.progress = max(0.0, min(1.0, float(value)))
        except (TypeError, ValueError):
            self.progress = 0.0
        if self.progress_control is not None:
            try:
                self.progress_control.value = self.progress
            except Exception:
                pass
        self.safe_update()

    def safe_update(self) -> None:
        if self.page is None:
            return
        try:
            self.page.update()
        except Exception:
            pass

    def toast(self, message: str) -> None:
        if self.page is None:
            return
        snack = ft.SnackBar(
            ft.Text(message, color=TEXT, size=13),
            bgcolor=SURFACE_CONTAINER_HIGH,
        )
        # Flet 1.1.4 expõe page.open(); versões anteriores usam show_dialog/snack_bar.
        for method in ("open", "show_dialog"):
            try:
                getattr(self.page, method)(snack)
                return
            except Exception:
                continue
        try:
            self.page.snack_bar = snack
            snack.open = True
            self.page.update()
        except Exception:
            pass

    # ---------------- projetos ----------------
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
        return self.projects

    def load_project(self, name: str) -> Optional[Project]:
        try:
            self.current_project = self.project_manager.load_project(name)
            self.set_status(self.t("header.project") + f": {name}")
            return self.current_project
        except Exception as exc:
            self.toast(str(exc))
            self.log_line(str(exc), logging.ERROR)
            return None

    # ---------------- ações de projeto compartilhadas pela UI ----------------
    def create_project(self, name: str, source_file: Optional[str] = None) -> Project:
        """Cria, seleciona e propaga o novo projeto para todos os controles."""
        project = self.project_manager.create_project(name, source_file)
        self.current_project = project
        self.refresh_projects()
        # `self.log` é o logger do core (também ligado ao console da UI).
        self.log.info(f"[OK] Projeto {project.name} criado")
        self.project_changed()
        return project

    def delete_project(self, name: str) -> None:
        """Exclui um projeto e sincroniza header, sidebar, inspector e views."""
        self.project_manager.delete_project(name)
        if self.current_project and self.current_project.name == name:
            self.current_project = None
        self.refresh_projects()
        self.log.info(f"[OK] Projeto {name} excluído")
        self.project_changed()

    def select_project(self, name: str) -> Optional[Project]:
        """Seleciona o projeto ativo e propaga a mudança para a interface."""
        project = self.load_project(name)
        self.project_changed()
        return project

    def project_path(self, *parts: str) -> str:
        """Monta um caminho dentro do projeto atual (ou string vazia)."""
        if not self.current_project:
            return ""
        return str(self.current_project.dir.joinpath(*parts))

    # ---------------- ambiente ----------------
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
