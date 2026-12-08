"""Shell Flet 1.1.4: header horizontal + conteúdo + console + inspector.

A sidebar antiga não faz parte do shell (mantida apenas para compatibilidade de
imports). Toda a navegação passa pelas abas superiores e sub-abas dos grupos
Firmware/Mods, sem perder acesso às views do core.
"""
from __future__ import annotations

import logging
from typing import Dict

import flet as ft

from core.config import APP_NAME, VERSION, ensure_app_dirs, get_platform_key
from ui.components.header import GROUP_VIEWS, build_header, group_for, normalize_view
from ui.components.log_console import LogConsole
from ui.components.project_inspector import ProjectInspector
from ui.components.sidebar import Sidebar  # mantido para compatibilidade de imports
from ui.state import AppState
from ui.theme import (
    BG,
    BORDER,
    ERROR,
    MUTED,
    PRIMARY,
    RADIUS_CARD,
    SURFACE,
    SURFACE_CONTAINER_HIGH,
)
from ui.views import (
    BootView,
    BuildView,
    DashboardView,
    ExtractorView,
    FilesExplorerView,
    FilesGroupView,
    FirmwareView,
    CompileGroupView,
    ModsView,
    ModernDashboardView,
    ModifyGroupView,
    PatchingView,
    ScriptsView,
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
        self.header = None
        self.log_console: LogConsole | None = None
        self.sidebar: Sidebar | None = None  # desabilitada no shell HUD
        self.inspector: ProjectInspector | None = None
        self.inspector_visible: bool | None = None
        self.inspector_collapsed: bool = False
        self.console_expanded: bool = False
        self.views: Dict[str, object] = {}

        self.page.title = f"{APP_NAME} v{VERSION}"
        self.page.theme_mode = ft.ThemeMode.DARK
        self.page.bgcolor = BG
        self.page.padding = 0
        try:
            self.page.theme = ft.Theme(
                color_scheme_seed=PRIMARY,
                use_material3=True,
                font_family="Roboto",
            )
        except Exception:
            pass
        # No mobile (Android) não há janela redimensionável: ignorar limites.
        if get_platform_key() != "android_arm64":
            try:
                self.page.window.min_width = 1024
                self.page.window.min_height = 680
            except Exception:
                try:
                    self.page.window_min_width = 1024
                    self.page.window_min_height = 680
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

        # Badge de logs do header acompanha o logger do core.
        self.state.add_log_listener(self._on_log_badge)

        self.state.refresh_projects()
        self._build_shell()

    # ---------------- shell ----------------
    def _build_shell(self) -> None:
        if self.log_console is not None:
            self.console_expanded = self.log_console.expanded
            self.log_console.dispose()
        if self.inspector is not None:
            self.inspector_collapsed = self.inspector.collapsed

        self.content_area = ft.Container(
            expand=True,
            padding=ft.Padding.all(16),
            bgcolor=BG,
            animate_opacity=150,
        )
        self.status_text = ft.Text(self.state.status_text, size=12, color=MUTED)
        self.progress_bar = ft.ProgressBar(
            width=160,
            value=self.state.progress,
            color=PRIMARY,
            bgcolor=SURFACE_CONTAINER_HIGH,
            bar_height=6,
            border_radius=999,
        )
        self.state.status_control = self.status_text
        self.state.progress_control = self.progress_bar

        self.inspector = ProjectInspector(self.state, width=300)
        if self.inspector_visible is None:
            try:
                self.inspector_visible = (self.page.width or 1100) >= 1100
            except Exception:
                self.inspector_visible = True
        self.inspector.container.visible = self.inspector_visible
        if self.inspector_collapsed and not self.inspector.collapsed:
            self.inspector.toggle()

        self.header = build_header(
            self.state,
            on_language_change=self.change_locale,
            on_toggle_inspector=self._toggle_inspector,
            on_logs_toggle=self._toggle_logs,
            on_navigate=self.show_view,
            on_quick_action=lambda: self.show_view("build"),
        )
        self.header.refresh_badge()

        self.log_console = LogConsole(self.state, expanded=self.console_expanded)

        # Views "folha" (core) continuam intactas; grupos apenas as agrupam.
        leaf_views: Dict[str, object] = {
            "dashboard": ModernDashboardView(self.state),
            "workspace": DashboardView(self.state),
            "extractor": ExtractorView(self.state),
            "partitions": PartitionsView(self.state),
            "super": SuperView(self.state),
            "boot": BootView(self.state),
            "tweaks": TweaksView(self.state),
            "patching": PatchingView(self.state),
            "build": BuildView(self.state),
            "settings": SettingsView(self.state),
            "scripts": ScriptsView(self.state),
            "explorer": FilesExplorerView(self.state),
        }
        self.views = {
            **leaf_views,
            "project": FilesGroupView(self.state, leaf_views),
            "modify": ModifyGroupView(self.state, leaf_views),
            "compile": CompileGroupView(self.state, leaf_views),
            # aliases antigos mantidos para compatibilidade
            "files": FilesGroupView(self.state, leaf_views),
            "firmware": FirmwareView(self.state, leaf_views),
            "mods": ModsView(self.state, leaf_views),
        }

        try:
            narrow = (self.page.width or 1280) < 900
        except Exception:
            narrow = False
        self.sidebar = Sidebar(
            self.state,
            on_change=self.show_view,
            icons_only=narrow,
        )
        self.sidebar.select(group_for(self.state.current_view))
        self.sidebar_divider = ft.VerticalDivider(width=1, color=BORDER)
        self.inspector_divider = ft.VerticalDivider(width=1, color=BORDER, visible=self.inspector_visible)
        body = ft.Row(
            [self.sidebar, self.sidebar_divider, self.content_area, self.inspector_divider, self.inspector.container],
            expand=True,
            spacing=0,
        )
        footer = ft.Container(
            bgcolor=SURFACE,
            border=ft.Border(top=ft.BorderSide(1, BORDER)),
            border_radius=ft.BorderRadius.only(top_left=RADIUS_CARD, top_right=RADIUS_CARD),
            padding=ft.Padding.symmetric(horizontal=18, vertical=8),
            content=ft.Row(
                [self.status_text, self.progress_bar],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                spacing=12,
            ),
        )

        root = ft.Column(
            [self.header, body, self.log_console.container, footer],
            spacing=0,
        )
        try:
            self.page.controls.clear()
        except Exception:
            pass
        self.page.add(root)
        self.header.select(self.state.current_view)
        self._rebuild_content()

    def _rebuild_content(self) -> None:
        key = self.state.current_view
        # Leaf views belonging to a group are rendered through the group
        # container so the sub-tabs (Extrator / Partições / Super / Boot,
        # Debloater / Patching / Build) remain visible.
        group = next((g for g, keys in GROUP_VIEWS.items() if key in keys), None)
        view_key = group if group and group in self.views else key
        view = self.views.get(view_key)
        if view is None or self.content_area is None:
            return
        try:
            self.content_area.content = view.build()
            view.on_show()
        except Exception as exc:
            self.state.log_line(f"Falha ao construir view {key}: {exc}", logging.ERROR)
            self.content_area.content = ft.Text(str(exc), color=ERROR, size=13)
        self.state.safe_update()

    # ---------------- navegação ----------------
    def show_view(self, key: str) -> None:
        # Group keys with their own container ("files", "scripts", ...) are
        # rendered directly; aliases such as "bootlab"/"afp" fall back to the
        # first leaf view of the group.
        if key not in self.views:
            key = normalize_view(key)
        if key not in self.views:
            return
        self.state.current_view = key
        if self.header is not None:
            self.header.select(key)
        sidebar = getattr(self, "sidebar", None)
        if sidebar is not None:
            sidebar.select(group_for(key))
        self._rebuild_content()

    def _on_nav(self, e) -> None:
        """Compatibilidade com navigators antigos baseados em selected_index."""
        index = e.control.selected_index
        keys = ["dashboard", "firmware", "mods", "settings"]
        if 0 <= index < len(keys):
            self.show_view(keys[index])

    # ---------------- projetos / inspector ----------------
    def _projects_changed(self) -> None:
        """Único ponto de sincronização de projeto para todos os controles."""
        state = self.state
        state.refresh_projects()

        if self.header is not None:
            self.header.refresh_projects()
        if state.inspector is not None:
            state.inspector.refresh()
        self._rebuild_content()
        state.safe_update()

    def _project_changed(self, name: str) -> None:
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

    def _toggle_logs(self) -> None:
        """Desktop: expande o painel inferior. Mobile: abre a gaveta escura."""
        if self.log_console is None:
            return
        width = getattr(self.page, "width", None) or 0
        if width and width < 900:
            self.log_console.open_drawer()
        else:
            self.log_console.toggle()

    def _on_log_badge(self, _line: str) -> None:
        if self.header is not None:
            self.header.refresh_badge(self.state.unread_logs)

    def _on_resize(self, e) -> None:
        """Em telas estreitas o inspector sai do shell e vira drawer via header."""
        width = getattr(e, "width", None) or getattr(self.page, "width", None)
        if not width:
            return
        sidebar = getattr(self, "sidebar", None)
        if sidebar is not None:
            sidebar.set_icons_only(width < 900)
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
        if self.header is not None:
            self.header.refresh_projects()
        self.show_view(current)
        self.state.safe_update()
        self.state.toast(f"{self.state.t('settings.language')}: {locale}")


def main(page: ft.Page) -> None:
    """Entry point para ft.run(main)."""
    ensure_app_dirs()
    IkarioApp(page)
