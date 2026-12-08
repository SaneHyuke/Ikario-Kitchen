"""Cabeçalho HUD horizontal: logo, projeto, abas e ações rápidas.

Substitui a NavigationRail pesada por uma barra superior limpa com quatro
abas (Dashboard / Firmware / Mods / Settings). As views antigas continuam
acessíveis como sub-abas dentro de Firmware e Mods (ver ``GROUP_VIEWS``).
"""
from __future__ import annotations

import logging
from typing import Callable, Dict, List, Optional, Tuple

import flet as ft

from core.config import APP_NAME, VERSION, get_platform_key
from ui.state import AppState
from ui.theme import (
    ACCENT,
    ACCENT_DIM,
    BORDER,
    CARD_ALT,
    ERROR,
    MUTED,
    ON_ACCENT,
    SUCCESS,
    SURFACE,
    TEXT,
    TRANSPARENT,
    WARNING,
    glow_dot,
)

# Grupos de navegação: aba superior -> views existentes.
GROUP_VIEWS: Dict[str, Tuple[str, ...]] = {
    "dashboard": ("dashboard",),
    "firmware": ("extractor", "partitions", "super", "boot"),
    "mods": ("tweaks", "patching", "build"),
    "settings": ("settings",),
}
GROUP_DEFAULT: Dict[str, str] = {key: views[0] for key, views in GROUP_VIEWS.items()}

TABS: Tuple[Tuple[str, str, object], ...] = (
    ("dashboard", "nav.dashboard", ft.Icons.SPACE_DASHBOARD_ROUNDED),
    ("firmware", "nav.firmware", ft.Icons.MEMORY),
    ("mods", "nav.mods", ft.Icons.TUNE),
    ("settings", "nav.settings", ft.Icons.SETTINGS_OUTLINED),
)


def group_for(view_key: str) -> str:
    """Retorna a aba superior responsável por ``view_key``."""
    for group, keys in GROUP_VIEWS.items():
        if view_key == group or view_key in keys:
            return group
    return "dashboard"


def normalize_view(view_key: str) -> str:
    """Converte uma aba superior no primeiro destino válido do grupo."""
    if view_key in GROUP_DEFAULT:
        return GROUP_DEFAULT[view_key]
    return view_key


# ---------------------------------------------------------------------------
# Diálogos (Flet 1.1.4: page.open, com fallbacks)
# ---------------------------------------------------------------------------
def show_dialog(state: AppState, dialog: ft.AlertDialog) -> None:
    page = state.page
    if page is None:
        return
    for method in ("open", "show_dialog"):
        try:
            getattr(page, method)(dialog)
            return
        except Exception:
            continue
    try:
        dialog.open = True
        page.update()
    except Exception:
        pass


def close_dialog(state: AppState, dialog: ft.AlertDialog) -> None:
    page = state.page
    if page is None:
        return
    for method in ("pop_dialog", "close_dialog"):
        try:
            getattr(page, method)(dialog)
            return
        except Exception:
            continue
    try:
        dialog.open = False
        page.update()
    except Exception:
        pass


def new_project_dialog(state: AppState) -> ft.AlertDialog:
    t = state.t
    name_field = ft.TextField(
        label=t("header.project_name"),
        hint_text=t("header.new_project_hint"),
        autofocus=True,
        width=340,
        color=TEXT,
        filled=True,
        fill_color=CARD_ALT,
        border_color=BORDER,
        focused_border_color=ACCENT,
    )

    # Forward declaration: the dialog is referenced by the button callbacks below.
    dialog = None

    def create(_=None) -> None:
        nonlocal dialog
        name = (name_field.value or "").strip()
        if not name:
            state.toast(t("dashboard.name_required"))
            return
        try:
            state.create_project(name)
        except Exception as exc:
            state.toast(str(exc))
            state.log_line(str(exc), logging.ERROR)
            return
        if dialog is not None:
            close_dialog(state, dialog)
        state.rebuild_view()
        state.safe_update()

    def cancel(_=None) -> None:
        if dialog is not None:
            close_dialog(state, dialog)

    dialog = ft.AlertDialog(
        modal=True,
        bgcolor=SURFACE,
        alignment=ft.Alignment(0, -0.2),
        title=ft.Text(t("header.new_project_title"), color=TEXT, weight=ft.FontWeight.BOLD),
        content=ft.Column(
            [
                ft.Text(t("header.new_project_hint"), size=11, color=MUTED),
                name_field,
            ],
            spacing=8,
            tight=True,
        ),
        actions=[
            ft.TextButton(t("common.cancel"), on_click=cancel),
            ft.Button(
                content=t("common.create"),
                icon=ft.Icons.ADD,
                bgcolor=ACCENT,
                color=ON_ACCENT,
                on_click=create,
            ),
        ],
    )
    return dialog


# ---------------------------------------------------------------------------
# Cabeçalho
# ---------------------------------------------------------------------------
class HeaderBar(ft.Container):
    """Barra superior horizontal com abas e indicador ciano."""

    def __init__(
        self,
        state: AppState,
        on_language_change: Optional[Callable[[str], None]] = None,
        on_project_change: Optional[Callable[[str], None]] = None,
        on_toggle_inspector: Optional[Callable[[], None]] = None,
        on_logs_toggle: Optional[Callable[[], None]] = None,
        on_navigate: Optional[Callable[[str], None]] = None,
        on_quick_action: Optional[Callable[[], None]] = None,
    ):
        self.state = state
        self.t = state.t
        self.on_navigate = on_navigate or state.navigate
        self.on_project_change = on_project_change
        self.on_quick_action = on_quick_action or (lambda: self.on_navigate("build"))
        self.on_logs_toggle = on_logs_toggle
        self.active_group = group_for(state.current_view)

        self.tab_indicators: Dict[str, ft.Container] = {}
        self.tab_labels: Dict[str, ft.Text] = {}
        self.tab_icons: Dict[str, ft.Icon] = {}

        self.project_selector = ft.Dropdown(
            label=self.t("header.project_active"),
            value=state.current_project.name if state.current_project else None,
            options=[ft.dropdown.Option(p.name) for p in state.projects],
            width=190,
            dense=True,
            text_size=12,
            color=TEXT,
            filled=True,
            fill_color=CARD_ALT,
            border_color=BORDER,
            focused_border_color=ACCENT,
            on_select=self._project_selected,
        )
        state.header_project_selector = self.project_selector

        locales = state.i18n.available_locales()
        current_locale = state.i18n.locale if state.i18n.locale in locales else (locales[0] if locales else "pt_BR")
        self.language = ft.Dropdown(
            label=self.t("header.language"),
            value=current_locale,
            options=[ft.dropdown.Option(code) for code in locales],
            width=104,
            dense=True,
            text_size=12,
            color=TEXT,
            filled=True,
            fill_color=CARD_ALT,
            border_color=BORDER,
            focused_border_color=ACCENT,
            on_select=lambda e: on_language_change(e.control.value) if on_language_change and e.control.value else None,
        )

        self.slot = ft.Dropdown(
            label=self.t("header.slot"),
            value=getattr(state, "slot", "auto") or "auto",
            options=[ft.dropdown.Option(x) for x in ("auto", "a", "b", "a_only")],
            width=104,
            dense=True,
            text_size=12,
            color=TEXT,
            filled=True,
            fill_color=CARD_ALT,
            border_color=BORDER,
            focused_border_color=ACCENT,
            on_select=lambda e: setattr(state, "slot", e.control.value or "auto"),
        )

        self.logs_badge = ft.Container(
            content=ft.Text("", size=9, color="#FFFFFF", weight=ft.FontWeight.BOLD),
            bgcolor=ERROR,
            border_radius=8,
            width=18,
            height=18,
            alignment=ft.Alignment(0, 0),
            visible=False,
        )
        self.logs_button = ft.IconButton(
            icon=ft.Icons.NOTIFICATIONS_NONE,
            icon_color=MUTED,
            tooltip=self.t("header.logs"),
            on_click=self._logs_clicked,
        )
        log_stack = ft.Container(
            content=ft.Stack([self.logs_button, self.logs_badge], width=42, height=42),
            width=48,
            height=44,
        )

        self.inspector_button = ft.IconButton(
            icon=ft.Icons.VIEW_SIDEBAR_OUTLINED,
            icon_color=ACCENT,
            tooltip=self.t("header.inspector"),
            on_click=lambda _e: on_toggle_inspector() if on_toggle_inspector else None,
        )

        quick = ft.Button(
            content=self.t("header.quick_action"),
            icon=ft.Icons.PLAY_ARROW,
            bgcolor=ACCENT,
            color=ON_ACCENT,
            on_click=lambda _e: self._quick_clicked(),
        )

        ok_count, total_count = state.binary_counts()
        binaries_color = SUCCESS if ok_count == total_count else WARNING
        health = ft.Container(
            content=ft.Row(
                [
                    glow_dot(binaries_color, 6),
                    ft.Text(f"{ok_count}/{total_count}", size=11, color=binaries_color),
                ],
                spacing=6,
                tight=True,
            ),
            bgcolor=CARD_ALT,
            border=ft.Border.all(1, BORDER),
            border_radius=14,
            padding=ft.Padding.symmetric(horizontal=9, vertical=4),
        )

        left = ft.Row(
            [
                self._logo(),
                ft.Column(
                    [
                        ft.Text(APP_NAME, size=16, weight=ft.FontWeight.BOLD, color=TEXT),
                        ft.Text(f"{self.t('header.subtitle')} · v{VERSION}", size=9, color=MUTED),
                    ],
                    spacing=0,
                    tight=True,
                ),
                self.project_selector,
                ft.Button(
                    content=self.t("header.new_project"),
                    icon=ft.Icons.ADD,
                    bgcolor=ACCENT_DIM,
                    color=ACCENT,
                    on_click=lambda _e: show_dialog(state, new_project_dialog(state)),
                ),
            ],
            spacing=10,
            wrap=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

        right = ft.Row(
            [
                health,
                ft.Text(get_platform_key(), size=10, color=MUTED),
                self.slot,
                self.language,
                log_stack,
                self.inspector_button,
                quick,
            ],
            spacing=8,
            wrap=True,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )

        tabs = ft.Row(self._tabs(), spacing=0, wrap=True)

        super().__init__(
            bgcolor=SURFACE,
            border=ft.Border(bottom=ft.BorderSide(1, BORDER)),
            padding=ft.Padding.symmetric(horizontal=16, vertical=6),
            content=ft.Column(
                [
                    ft.Row(
                        [left, right],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        wrap=True,
                        spacing=10,
                    ),
                    tabs,
                ],
                spacing=6,
            ),
        )
        self.select(state.current_view)
        self.refresh_badge()

    # ---------------- controlos ----------------
    def _logo(self) -> ft.Container:
        """Logo geométrica ciano (losango dentro de um quadrado)."""
        return ft.Container(
            width=30,
            height=30,
            border=ft.Border.all(2, ACCENT),
            border_radius=5,
            bgcolor=ACCENT_DIM,
            alignment=ft.Alignment(0, 0),
            content=ft.Container(
                width=10,
                height=10,
                bgcolor=ACCENT,
                border_radius=2,
                shadow=ft.BoxShadow(blur_radius=8, color=ACCENT),
            ),
            tooltip=APP_NAME,
        )

    def _tabs(self) -> List[ft.Control]:
        controls: List[ft.Control] = []
        for key, label_key, icon in TABS:
            selected = key == self.active_group
            color = ACCENT if selected else MUTED
            indicator = ft.Container(
                height=2,
                bgcolor=ACCENT if selected else TRANSPARENT,
            )
            label = ft.Text(
                self.t(label_key),
                size=12,
                color=color,
                weight=ft.FontWeight.BOLD if selected else ft.FontWeight.NORMAL,
            )
            icon_control = ft.Icon(icon, color=color, size=15)
            self.tab_indicators[key] = indicator
            self.tab_labels[key] = label
            self.tab_icons[key] = icon_control
            controls.append(
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Row([icon_control, label], spacing=7, tight=True),
                            indicator,
                        ],
                        spacing=4,
                        tight=True,
                    ),
                    padding=ft.Padding.symmetric(horizontal=14, vertical=4),
                    on_click=lambda _e, k=key: self.on_navigate(k),
                )
            )
        return controls

    # ---------------- eventos ----------------
    def _project_selected(self, e) -> None:
        name = e.control.value
        if not name:
            return
        # AppState.select_project já dispara state.project_changed(), que
        # sincroniza inspector, header e views; o callback extra é opcional.
        self.state.select_project(name)
        if self.on_project_change:
            self.on_project_change(name)

    def _logs_clicked(self, _e=None) -> None:
        if self.on_logs_toggle:
            self.on_logs_toggle()
        self.refresh_badge(0)

    def _quick_clicked(self) -> None:
        self.on_quick_action()

    # ---------------- sincronização ----------------
    def select(self, view_key: str) -> None:
        """Atualiza o indicador da aba superior para ``view_key``."""
        self.active_group = group_for(view_key)
        for key, indicator in self.tab_indicators.items():
            active = key == self.active_group
            indicator.bgcolor = ACCENT if active else TRANSPARENT
            label = self.tab_labels[key]
            label.color = ACCENT if active else MUTED
            label.weight = ft.FontWeight.BOLD if active else ft.FontWeight.NORMAL
            icon = self.tab_icons[key]
            icon.color = ACCENT if active else MUTED
        self._safe_update()

    def refresh_badge(self, count: Optional[int] = None) -> None:
        """Atualiza o badge numérico de logs não lidos."""
        value = self.state.unread_logs if count is None else count
        value = max(0, min(99, int(value or 0)))
        self.logs_badge.visible = value > 0
        self.logs_badge.content.value = str(value) if value else ""
        self._safe_update()

    def refresh_projects(self) -> None:
        names = [p.name for p in self.state.projects]
        self.project_selector.options = [ft.dropdown.Option(name) for name in names]
        current = self.state.current_project.name if self.state.current_project else None
        self.project_selector.value = current if current in names else (names[0] if names else None)
        self._safe_update()

    def _safe_update(self) -> None:
        try:
            self.update()
        except Exception:
            pass


def build_header(
    state: AppState,
    on_language_change: Optional[Callable[[str], None]] = None,
    on_project_change: Optional[Callable[[str], None]] = None,
    on_toggle_inspector: Optional[Callable[[], None]] = None,
    on_logs_toggle: Optional[Callable[[], None]] = None,
    on_navigate: Optional[Callable[[str], None]] = None,
    on_quick_action: Optional[Callable[[], None]] = None,
) -> HeaderBar:
    """Monta o cabeçalho superior do shell (compatível com chamadas antigas)."""
    return HeaderBar(
        state,
        on_language_change=on_language_change,
        on_project_change=on_project_change,
        on_toggle_inspector=on_toggle_inspector,
        on_logs_toggle=on_logs_toggle,
        on_navigate=on_navigate,
        on_quick_action=on_quick_action,
    )
