"""Tema visual HUD / Cyber Dark e helpers reutilizáveis (Flet 1.1.4).

A paleta foi redesenhada para um visual escuro, limpo e técnico. Os helpers
antigos (``card``, ``metric_card`` via ui.components.cards, ``section_title``,
etc.) foram preservados para não quebrar as views existentes.
"""
from __future__ import annotations

from typing import Any, Callable, Optional

import flet as ft

# ---------------------------------------------------------------------------
# Paleta Cyber Dark / HUD
# ---------------------------------------------------------------------------
BG = "#080B10"              # fundo principal
SURFACE = "#0F1520"         # superfícies / cards
CARD = SURFACE              # compatibilidade com os helpers antigos
CARD_ALT = "#141D2A"        # superfície secundária
BORDER = "#1E2D3D"          # bordas discretas
ACCENT = "#00E5FF"          # ciano (borda ativa / destaque)
ACCENT_DIM = "#0B3A47"      # ciano apagado (preenchimentos sutis)
ON_ACCENT = "#050A0F"       # texto sobre botões primários ciano

TEXT = "#FFFFFF"            # texto principal
MUTED = "#8A9BB2"           # texto secundário

TABLE_HEADER = "#0B1018"    # cabeçalho de tabelas
CONSOLE = "#0A0F17"         # fundo do console / gaveta de logs
LOG_BG = CONSOLE            # compatibilidade

SUCCESS = "#00FF88"         # sucesso / ponto verde
WARNING = "#FFCC00"         # aviso / ponto âmbar
ERROR = "#FF4444"           # erro / ponto vermelho

TRANSPARENT = "#00000000"
CARD_HOLDER = SURFACE       # compatibilidade com ui.components.log_console

# Aliases semânticos usados por algumas views.
HEADER_BG = SURFACE
FOOTER_BG = CONSOLE


# ---------------------------------------------------------------------------
# Helpers básicos
# ---------------------------------------------------------------------------
def glow_dot(color: str = ACCENT, size: float = 7) -> ft.Container:
    """Ponto luminoso usado no canto dos cards e nos indicadores de status."""
    return ft.Container(
        width=size,
        height=size,
        bgcolor=color,
        border_radius=size / 2,
        shadow=ft.BoxShadow(blur_radius=10, spread_radius=1, color=color),
    )


def glow_card(
    content: ft.Control,
    glow: str = ACCENT,
    *,
    show_dot: bool = True,
    dot_size: float = 7,
    **kwargs: Any,
) -> ft.Container:
    """Card HUD com ponto luminoso no canto superior esquerdo.

    ``glow`` aceita ``ACCENT`` (ciano), ``SUCCESS`` (verde) ou ``ERROR``
    (vermelho). O conteúdo é envolvido em uma coluna que mantém o ponto no
    topo, sem sobrepor o texto.
    """
    options: dict[str, Any] = {
        "bgcolor": SURFACE,
        "border": ft.Border.all(1, BORDER),
        "border_radius": 10,
        "padding": ft.Padding.all(14),
    }
    options.update(kwargs)

    children: list[ft.Control] = []
    if show_dot:
        children.append(
            ft.Row(
                [glow_dot(glow, dot_size)],
                alignment=ft.MainAxisAlignment.START,
            )
        )
    children.append(content)
    return ft.Container(
        content=ft.Column(children, spacing=8, expand=True, tight=True),
        **options,
    )


def card(content: ft.Control, **kwargs: Any) -> ft.Container:
    """Cartão padrão com borda e preenchimento consistentes."""
    options: dict[str, Any] = {
        "bgcolor": SURFACE,
        "border": ft.Border.all(1, BORDER),
        "border_radius": 10,
        "padding": 14,
    }
    options.update(kwargs)
    return ft.Container(content=content, **options)


def section_title(text: str, **kwargs: Any) -> ft.Text:
    """Título de seção dentro de um cartão."""
    options: dict[str, Any] = {
        "value": text,
        "size": 13,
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
    options: dict[str, Any] = {
        "bgcolor": ACCENT,
        "color": ON_ACCENT,
        "style": ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=6)),
    }
    options.update(kwargs)
    return ft.Button(content=text, icon=icon, on_click=on_click, **options)


def ghost_button(
    text: str,
    on_click: Optional[Callable] = None,
    icon: Any = None,
    **kwargs: Any,
) -> ft.Button:
    """Botão ciano em destaque sobre fundo escuro (borda + texto ciano)."""
    options: dict[str, Any] = {
        "bgcolor": ACCENT_DIM,
        "color": ACCENT,
        "style": ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=6)),
    }
    options.update(kwargs)
    return ft.Button(content=text, icon=icon, on_click=on_click, **options)


def outlined_button(
    text: str,
    on_click: Optional[Callable] = None,
    icon: Any = None,
    **kwargs: Any,
) -> ft.OutlinedButton:
    """Botão secundário com borda HUD."""
    style = kwargs.pop("style", None) or ft.ButtonStyle(
        color=TEXT,
        shape=ft.RoundedRectangleBorder(radius=6),
    )
    return ft.OutlinedButton(content=text, icon=icon, on_click=on_click, style=style, **kwargs)


def text_button(
    text: str,
    on_click: Optional[Callable] = None,
    icon: Any = None,
    **kwargs: Any,
) -> ft.TextButton:
    """Botão de texto para ações leves."""
    options: dict[str, Any] = {"style": ft.ButtonStyle(color=MUTED)}
    options.update(kwargs)
    return ft.TextButton(content=text, icon=icon, on_click=on_click, **options)


def status_badge(text: str, color: Optional[str] = None, **kwargs: Any) -> ft.Container:
    """Pequeno selo colorido para estados (OK/Faltando/etc.)."""
    badge_color = color or MUTED
    options: dict[str, Any] = {
        "bgcolor": CARD_ALT,
        "border": ft.Border.all(1, BORDER),
        "border_radius": 14,
        "padding": ft.Padding.symmetric(horizontal=10, vertical=4),
    }
    options.update(kwargs)
    return ft.Container(
        content=ft.Row(
            [
                glow_dot(badge_color, 6),
                ft.Text(text, size=11, color=badge_color),
            ],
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
        "color": TEXT,
        "filled": True,
        "fill_color": CARD_ALT,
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
            [
                ft.Text(text, size=22, weight=ft.FontWeight.BOLD, color=TEXT),
                ft.Text(subtitle, size=11, color=MUTED),
            ],
            spacing=2,
        )
    return ft.Text(text, size=22, weight=ft.FontWeight.BOLD, color=TEXT)


def scroll_column(controls: list[ft.Control], **kwargs: Any) -> ft.Column:
    """Coluna rolável usada como conteúdo das views."""
    options: dict[str, Any] = {
        "controls": controls,
        "spacing": 12,
        "scroll": ft.ScrollMode.AUTO,
        "expand": True,
    }
    options.update(kwargs)
    return ft.Column(**options)


def data_grid(
    columns: list[ft.DataColumn],
    rows: list[ft.DataRow],
    **kwargs: Any,
) -> ft.DataTable:
    """Tabela estilo DataGrid (Flet 1.1.4 não expõe ``ft.DataGrid``).

    Mantém a API de ``ft.DataTable`` com cabeçalho escuro e linhas HUD.
    """
    options: dict[str, Any] = {
        "columns": columns,
        "rows": rows,
        "heading_row_color": TABLE_HEADER,
        "heading_row_height": 38,
        "heading_text_style": ft.TextStyle(color=ACCENT, size=11, weight=ft.FontWeight.BOLD),
        "data_row_color": SURFACE,
        "data_text_style": ft.TextStyle(color=TEXT, size=12),
        "divider_thickness": 1,
        "column_spacing": 14,
        "horizontal_lines": ft.BorderSide(1, BORDER),
        "vertical_lines": ft.BorderSide(1, BORDER),
        "border": ft.Border.all(1, BORDER),
        "border_radius": 8,
    }
    options.update(kwargs)
    return ft.DataTable(**options)

# Digital Ocean / shadcn-like modern palette (dashboard v2)
MODERN_BG = "#0A0A10"
MODERN_SURFACE = "#151522"
MODERN_CARD = "#1C1C2E"
MODERN_BORDER = "#2A2A3C"
MODERN_PRIMARY = "#00D4FF"
MODERN_SUCCESS = "#00FF94"
MODERN_WARNING = "#FFC107"
MODERN_ERROR = "#FF5252"
MODERN_TEXT = "#E8E8F0"
MODERN_TEXT_SECONDARY = "#9494A8"
