"""Cabeçalho: projeto, slot, status de binários e idioma."""
from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from core.config import APP_NAME, VERSION, get_platform_key
from ui.state import AppState
from ui.theme import ACCENT, BORDER, CARD, MUTED, SUCCESS, WARNING, TEXT


def build_header(
    state: AppState,
    on_language_change: Optional[Callable[[str], None]] = None,
    on_project_change: Optional[Callable[[str], None]] = None,
) -> ft.Container:
    """Monta o cabeçalho superior do shell."""
    t = state.t
    project_name = state.current_project.name if state.current_project else t("header.project_none")
    ok_count, total_count = state.binary_counts()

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

    binaries_color = SUCCESS if ok_count == total_count else WARNING
    binaries_label = f"{ok_count}/{total_count} {t('header.binaries')}"

    def project_chip() -> ft.Control:
        return ft.Container(
            bgcolor=CARD,
            border=ft.Border.all(1, BORDER),
            border_radius=8,
            padding=ft.Padding.symmetric(horizontal=12, vertical=6),
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.FOLDER, color=ACCENT, size=16),
                    ft.Text(project_name, size=13, weight=ft.FontWeight.BOLD, color=TEXT),
                ],
                spacing=6,
                tight=True,
            ),
        )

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
        ],
        spacing=10,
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
        ],
        spacing=12,
        wrap=True,
    )

    return ft.Container(
        bgcolor="#1A1A1A",
        border=ft.Border.all(1, BORDER),
        padding=ft.Padding.symmetric(horizontal=18, vertical=10),
        content=ft.Row(
            [left, ft.Row([project_chip()], spacing=8), right],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            wrap=True,
            spacing=12,
        ),
    )
