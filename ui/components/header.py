"""Cabeçalho: projeto ativo, novo projeto, inspector e idioma."""
from __future__ import annotations

import logging
from typing import Callable, Optional

import flet as ft

from core.config import APP_NAME, VERSION, get_platform_key
from ui.state import AppState
from ui.theme import ACCENT, BORDER, CARD, MUTED, SUCCESS, WARNING, TEXT


def _show_dialog(state: AppState, dialog: ft.AlertDialog) -> None:
    """Flet 1.x: page.show_dialog(); mantém fallback para versões antigas."""
    page = state.page
    if page is None:
        return
    try:
        page.show_dialog(dialog)
        return
    except Exception:
        pass
    try:
        dialog.open = True
        page.update()
    except Exception:
        pass


def _close_dialog(state: AppState, dialog: ft.AlertDialog) -> None:
    page = state.page
    if page is None:
        return
    try:
        page.pop_dialog()
        return
    except Exception:
        pass
    try:
        dialog.open = False
        page.update()
    except Exception:
        pass


def _new_project_dialog(state: AppState) -> ft.AlertDialog:
    t = state.t
    name_field = ft.TextField(
        label=t("header.project_name"),
        hint_text=t("header.new_project_hint"),
        autofocus=True,
        width=360,
        on_submit=None,
    )

    def create(_=None) -> None:
        name = (name_field.value or "").strip()
        if not name:
            state.toast(t("dashboard.name_required"))
            return
        try:
            # state.create_project já loga "[OK] Projeto <nome> criado" via state.log
            # e notifica header, sidebar, inspector e a view atual.
            state.create_project(name)
        except Exception as exc:
            state.toast(str(exc))
            state.log_line(str(exc), logging.ERROR)
            return
        _close_dialog(state, dialog)
        state.rebuild_view()
        state.safe_update()

    def cancel(_=None) -> None:
        _close_dialog(state, dialog)

    dialog = ft.AlertDialog(
        modal=True,
        alignment=ft.Alignment(0, -0.2),
        title=ft.Text(t("header.new_project_title")),
        content=ft.Column(
            [
                ft.Text(t("header.new_project_hint"), size=12, color=MUTED),
                name_field,
            ],
            spacing=8,
            tight=True,
        ),
        actions=[
            ft.TextButton(t("common.cancel"), on_click=cancel),
            ft.Button(content=t("common.create"), icon=ft.Icons.ADD, on_click=create),
        ],
    )
    return dialog


def build_header(
    state: AppState,
    on_language_change: Optional[Callable[[str], None]] = None,
    on_project_change: Optional[Callable[[str], None]] = None,
    on_toggle_inspector: Optional[Callable[[], None]] = None,
) -> ft.Container:
    """Monta o cabeçalho superior do shell."""
    t = state.t
    current_name = state.current_project.name if state.current_project else None

    locales = state.i18n.available_locales()
    current_locale = state.i18n.locale if state.i18n.locale in locales else (locales[0] if locales else "pt_BR")
    language = ft.Dropdown(
        label=t("header.language"),
        width=130,
        value=current_locale,
        options=[ft.dropdown.Option(code) for code in locales],
        on_select=lambda e: on_language_change(e.control.value) if on_language_change and e.control.value else None,
    )

    slot = ft.Dropdown(
        label=t("header.slot"),
        width=130,
        value=getattr(state, "slot", "auto"),
        options=[
            ft.dropdown.Option("auto"),
            ft.dropdown.Option("a"),
            ft.dropdown.Option("b"),
            ft.dropdown.Option("a_only"),
        ],
        on_select=lambda e: setattr(state, "slot", e.control.value or "auto"),
    )

    def _project_selected(e) -> None:
        name = e.control.value
        if not name:
            return
        # state.select_project atualiza estado + todos os controles de projeto.
        state.select_project(name)
        if on_project_change:
            on_project_change(name)

    project_selector = ft.Dropdown(
        label=t("header.project"),
        width=190,
        value=current_name,
        options=[ft.dropdown.Option(p.name) for p in state.projects],
        on_select=_project_selected,
    )
    state.header_project_selector = project_selector

    new_project_button = ft.Button(
        content=t("header.new_project"),
        icon=ft.Icons.ADD,
        bgcolor=ACCENT,
        color="#FFFFFF",
        on_click=lambda _e: _show_dialog(state, _new_project_dialog(state)),
    )

    inspector_button = ft.IconButton(
        icon=ft.Icons.VIEW_SIDEBAR,
        tooltip=t("header.inspector"),
        on_click=lambda _e: on_toggle_inspector() if on_toggle_inspector else None,
    )

    ok_count, total_count = state.binary_counts()
    binaries_color = SUCCESS if ok_count == total_count else WARNING
    binaries_label = f"{ok_count}/{total_count} {t('header.binaries')}"

    left = ft.Row(
        [
            ft.Icon(ft.Icons.KITCHEN, color=ACCENT, size=28),
            ft.Column(
                [
                    ft.Text(APP_NAME, size=19, weight=ft.FontWeight.BOLD),
                    ft.Text(t("header.subtitle"), size=10, color=MUTED),
                ],
                spacing=0,
            ),
            ft.Container(
                bgcolor="#0F2A35",
                border_radius=8,
                padding=ft.Padding.symmetric(horizontal=7, vertical=3),
                content=ft.Text(f"v{VERSION}", size=10, color=ACCENT),
            ),
            project_selector,
            new_project_button,
        ],
        spacing=10,
        wrap=True,
    )

    right = ft.Row(
        [
            ft.Container(
                bgcolor=CARD,
                border=ft.Border.all(1, BORDER),
                border_radius=8,
                padding=ft.Padding.symmetric(horizontal=10, vertical=6),
                content=ft.Row(
                    [
                        ft.Icon(ft.Icons.STORAGE, color=binaries_color, size=15),
                        ft.Text(binaries_label, size=12, color=binaries_color),
                    ],
                    spacing=6,
                    tight=True,
                ),
            ),
            ft.Text(f"{t('header.platform')}: {get_platform_key()}", size=11, color=MUTED),
            slot,
            language,
            inspector_button,
        ],
        spacing=12,
        wrap=True,
    )

    return ft.Container(
        bgcolor="#1A1A1A",
        border=ft.Border.all(1, BORDER),
        padding=ft.Padding.symmetric(horizontal=18, vertical=10),
        content=ft.Row(
            [left, right],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            wrap=True,
            spacing=12,
        ),
    )
