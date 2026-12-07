"""Tema visual e helpers de controle reutilizáveis (Flet 1.1.4)."""
from __future__ import annotations

from typing import Any, Callable, Optional

import flet as ft

# Paleta
BG = "#121212"
CARD = "#1E1E1E"
CARD_ALT = "#242424"
BORDER = "#2C2C2C"
ACCENT = "#00A8E8"
SUCCESS = "#00C853"
WARNING = "#FFB300"
ERROR = "#FF5252"
LOG_BG = "#0D0D0D"
TEXT = "#EAEAEA"
MUTED = "#A0A0A0"


def card(content: ft.Control, **kwargs: Any) -> ft.Container:
    """Cartão padrão com borda e preenchimento consistentes."""
    options: dict[str, Any] = {
        "bgcolor": CARD,
        "border": ft.Border.all(1, BORDER),
        "border_radius": 12,
        "padding": 16,
    }
    options.update(kwargs)
    return ft.Container(content=content, **options)


def section_title(text: str, **kwargs: Any) -> ft.Text:
    """Título de seção dentro de um cartão."""
    options: dict[str, Any] = {
        "value": text,
        "size": 15,
        "weight": ft.FontWeight.BOLD,
        "color": TEXT,
    }
    options.update(kwargs)
    return ft.Text(**options)


def primary_button(
    text: str,
    on_click: Optional[Callable] = None,
    icon: Any = None,
    **kwargs: Any,
) -> ft.Button:
    """Botão de ação principal (ft.Button, não ElevatedButton)."""
    options: dict[str, Any] = {"bgcolor": ACCENT, "color": "#FFFFFF"}
    options.update(kwargs)
    return ft.Button(content=text, icon=icon, on_click=on_click, **options)


def outlined_button(
    text: str,
    on_click: Optional[Callable] = None,
    icon: Any = None,
    **kwargs: Any,
) -> ft.OutlinedButton:
    """Botão secundário."""
    return ft.OutlinedButton(content=text, icon=icon, on_click=on_click, **kwargs)


def text_button(
    text: str,
    on_click: Optional[Callable] = None,
    icon: Any = None,
    **kwargs: Any,
) -> ft.TextButton:
    """Botão de texto para ações leves."""
    return ft.TextButton(content=text, icon=icon, on_click=on_click, **kwargs)


def status_badge(text: str, color: Optional[str] = None, **kwargs: Any) -> ft.Container:
    """Pequeno selo colorido para estados (OK/Faltando/etc.)."""
    badge_color = color or MUTED
    options: dict[str, Any] = {
        "bgcolor": CARD_ALT,
        "border": ft.Border.all(1, BORDER),
        "border_radius": 16,
        "padding": ft.Padding.symmetric(horizontal=10, vertical=4),
    }
    options.update(kwargs)
    return ft.Container(
        content=ft.Row(
            [ft.Container(bgcolor=badge_color, width=8, height=8, border_radius=4), ft.Text(text, size=11, color=badge_color)],
            spacing=6,
            tight=True,
        ),
        **options,
    )


def input_field(
    label: str,
    value: Optional[str] = None,
    **kwargs: Any,
) -> ft.TextField:
    """Campo de texto padronizado."""
    options: dict[str, Any] = {
        "label": label,
        "value": value or "",
        "border_color": BORDER,
        "focused_border_color": ACCENT,
        "text_size": 13,
    }
    options.update(kwargs)
    return ft.TextField(**options)


def divider(**kwargs: Any) -> ft.Divider:
    """Separador horizontal."""
    options: dict[str, Any] = {"height": 1, "color": BORDER}
    options.update(kwargs)
    return ft.Divider(**options)


def page_title(text: str, subtitle: Optional[str] = None) -> ft.Control:
    """Cabeçalho de uma view."""
    if subtitle:
        return ft.Column(
            [ft.Text(text, size=26, weight=ft.FontWeight.BOLD), ft.Text(subtitle, size=12, color=MUTED)],
            spacing=2,
        )
    return ft.Text(text, size=26, weight=ft.FontWeight.BOLD)


def scroll_column(controls: list[ft.Control], **kwargs: Any) -> ft.Column:
    """Coluna rolável usada como conteúdo das views."""
    options: dict[str, Any] = {
        "controls": controls,
        "spacing": 16,
        "scroll": ft.ScrollMode.AUTO,
        "expand": True,
    }
    options.update(kwargs)
    return ft.Column(**options)
