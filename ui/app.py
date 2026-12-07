"""Orquestração do shell Flet: header + sidebar + views + console de logs."""
from __future__ import annotations

import logging
from typing import Dict

import flet as ft

from core.config import APP_NAME, VERSION, ensure_app_dirs
from ui.components.header import build_header
from ui.components.log_console import LogConsole
from ui.components.project_inspector import ProjectInspector
from ui.components.sidebar import Sidebar
from ui.state import AppState
from ui.theme import ACCENT, BORDER, BG, MUTED
from ui.views import (
    BootView,
    BuildView,
    DashboardView,
    ExtractorView,
    PatchingView,
    PartitionsView,
    SettingsView,
    SuperView,
    TweaksView,
)


class IkarioApp:
    """Shell da aplicação; cada troca de idioma reconstrói o shell."""

    def __init__(self, page: ft.Page):
        self.page = page
        self.state = AppState(page=page)
        self.log_console: LogConsole | None = None
        self.sidebar: Sidebar | None = None
        self.inspector: ProjectInspector | None = None
        self.inspector_visible: bool | None = None
        self.inspector_collapsed: bool = False
        self.views: Dict[str, object] = {}

        self.page.title = f"{APP_NAME} v{VERSION}"
        self.page.theme_mode = ft.ThemeMode.DARK
        self.page.bgcolor = BG
        self.page.padding = 0
        try:
            self.page.window.min_width = 1100
            self.page.window.min_height = 720
        except Exception:
            try:
                self.page.window_min_width = 1100
                self.page.window_min_height = 720
            except Exception:
                pass

        # FilePicker são Services registrados em page.services (nunca overlay).
        self.pickers: Dict[str, ft.FilePicker] = {
            "file": ft.FilePicker(),
            "dir": ft.FilePicker(),
            "save": ft.FilePicker(),
        }
        try:
            self.page.services.extend(list(self.pickers.values()))
        except Exception as exc:
            self.state.log_line(f"Falha ao registrar FilePicker: {exc}", logging.ERROR)
        self.state.pickers = self.pickers

        self.state.rebuild_view = self._rebuild_content
        self.state.change_locale = self.change_locale
        self.state.navigate = self.show_view
        self.state.project_changed = self._projects_changed

        try:
            self.page.on_resize = self._on_resize
        except Exception:
            pass

        self.state.refresh_projects()
        self._build_shell()

    # ---------------- shell ----------------
    def _build_shell(self) -> None:
        if self.log_console is not None:
            self.log_console.dispose()
        if self.inspector is not None:
            self.inspector_collapsed = self.inspector.collapsed

        self.content_area = ft.Container(expand=True, padding=ft.Padding.all(16))
        self.status_text = ft.Text(self.state.status_text, size=12, color=MUTED)
        self.progress_bar = ft.ProgressBar(width=180, value=self.state.progress, color=ACCENT)
        self.state.status_control = self.status_text
        self.state.progress_control = self.progress_bar

        self.sidebar = Sidebar(
            self.state,
            on_change=self.show_view,
            on_project=self._project_changed,
        )
        self.state.sidebar = self.sidebar

        self.inspector = ProjectInspector(self.state)
        if self.inspector_visible is None:
            try:
                self.inspector_visible = (self.page.width or 1100) >= 1100
            except Exception:
                self.inspector_visible = True
        self.inspector.container.visible = self.inspector_visible
        if self.inspector_collapsed and not self.inspector.collapsed:
            self.inspector.toggle()

        header = build_header(
            self.state,
            on_language_change=self.change_locale,
            on_toggle_inspector=self._toggle_inspector,
        )
        self.log_console = LogConsole(self.state)

        self.views = {
            "dashboard": DashboardView(self.state),
            "extractor": ExtractorView(self.state),
            "partitions": PartitionsView(self.state),
            "super": SuperView(self.state),
            "boot": BootView(self.state),
            "tweaks": TweaksView(self.state),
            "patching": PatchingView(self.state),
            "build": BuildView(self.state),
            "settings": SettingsView(self.state),
        }

        self.inspector_divider = ft.VerticalDivider(width=1, color=BORDER, visible=self.inspector_visible)
        body = ft.Row(
            [
                self.sidebar,
                ft.VerticalDivider(width=1, color=BORDER),
                self.content_area,
                self.inspector_divider,
                self.inspector.container,
            ],
            expand=True,
            spacing=0,
        )
        footer = ft.Container(
            bgcolor="#161616",
            border=ft.Border.all(1, BORDER),
            padding=ft.Padding.symmetric(horizontal=16, vertical=5),
            content=ft.Row(
                [self.status_text, self.progress_bar],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
        )

        root = ft.Column([header, body, self.log_console.container, footer], expand=True, spacing=0)
        try:
            self.page.controls.clear()
        except Exception:
            pass
        self.page.add(root)
        self.sidebar.select(self.state.current_view)
        self._rebuild_content()

    def _rebuild_content(self) -> None:
        key = self.state.current_view
        view = self.views.get(key)
        if view is None or self.content_area is None:
            return
        try:
            self.content_area.content = view.build()
            view.on_show()
        except Exception as exc:
            self.state.log_line(f"Falha ao construir view {key}: {exc}", logging.ERROR)
            self.content_area.content = ft.Text(str(exc), color=BORDER)
        self.state.safe_update()

    # ---------------- navegação ----------------
    def show_view(self, key: str) -> None:
        if key not in self.views:
            return
        self.state.current_view = key
        if self.sidebar is not None:
            self.sidebar.select(key)
        self._rebuild_content()

    # ---------------- projetos / inspector ----------------
    def _projects_changed(self) -> None:
        """Um único ponto de sincronização de projeto para todos os controles."""
        state = self.state
        state.refresh_projects()

        selector = state.header_project_selector
        if selector is not None:
            names = [p.name for p in state.projects]
            selector.options = [ft.dropdown.Option(name) for name in names]
            current = state.current_project.name if state.current_project else None
            selector.value = current if current in names else (names[0] if names else None)
            try:
                selector.update()
            except Exception:
                pass

        if self.sidebar is not None:
            self.sidebar.refresh_projects()
        if state.inspector is not None:
            state.inspector.refresh()
        self._rebuild_content()
        state.safe_update()

    def _project_changed(self, name: str) -> None:
        # A sidebar já trocou o projeto; propaga para header/inspector/views.
        self.state.select_project(name)

    def _toggle_inspector(self) -> None:
        """Mostra/oculta a coluna do inspector (útil em telas estreitas)."""
        self.inspector_visible = not bool(self.inspector_visible)
        if self.inspector is not None:
            self.inspector.container.visible = self.inspector_visible
        divider = getattr(self, "inspector_divider", None)
        if divider is not None:
            divider.visible = self.inspector_visible
        self.state.safe_update()

    def _on_resize(self, e) -> None:
        """Em telas estreitas o inspector sai do shell e vira drawer via header."""
        width = getattr(e, "width", None) or getattr(self.page, "width", None)
        if not width:
            return
        should_show = width >= 1100
        if self.inspector_visible == should_show:
            return
        self.inspector_visible = should_show
        if self.inspector is not None:
            self.inspector.container.visible = should_show
        divider = getattr(self, "inspector_divider", None)
        if divider is not None:
            divider.visible = should_show
        self.state.safe_update()

    def _on_nav(self, e) -> None:
        index = e.control.selected_index
        keys = list(self.views.keys())
        if 0 <= index < len(keys):
            self.show_view(keys[index])

    def change_locale(self, locale: str) -> None:
        if not locale:
            return
        try:
            self.state.i18n.load(locale)
        except Exception as exc:
            self.state.log_line(str(exc), logging.ERROR)
            return
        current = self.state.current_view
        self._build_shell()
        self.state.refresh_projects()
        if self.sidebar is not None:
            self.sidebar.refresh_projects()
        self.show_view(current)
        self.state.safe_update()
        self.state.toast(f"{self.state.t('settings.language')}: {locale}")


def main(page: ft.Page) -> None:
    """Entry point para ft.run(main)."""
    ensure_app_dirs()
    IkarioApp(page)
