"""Tema Material 3 Expressive (estilo "MIO Kitchen") para Flet 1.1.4.

A paleta anterior (HUD ciano) foi substituída por um Material You escuro:
superfícies tonais lilás/rosa, containers coloridos, cantos generosos e
tipografia expressiva. Todos os nomes e helpers antigos foram preservados como
aliases/wrappers para não quebrar as views existentes.

Novos helpers centralizados:
    ``m3_card``, ``m3_button_style``, ``tonal_icon_box``, ``chip`` e
    ``section_header``.
"""
from __future__ import annotations

from typing import Any, Callable, Optional

import flet as ft

# ---------------------------------------------------------------------------
# Paleta Material 3 Expressive / Material You (dark)
# ---------------------------------------------------------------------------
BG = "#0F1512"                       # fundo principal (surface)
SURFACE = "#0F1512"                  # surface
SURFACE_CONTAINER_LOW = "#171D19"    # surface container low
SURFACE_CONTAINER = "#1B211D"        # surface container
SURFACE_CONTAINER_HIGH = "#262B27"   # surface container high
CARD = SURFACE_CONTAINER_HIGH        # compatibilidade (helpers antigos)
CARD_ALT = "#303632"                 # surface container highest
BORDER = "#3F4945"                   # outline variant

PRIMARY = "#52DFB0"                  # verde-menta expressivo (MIO Kitchen)
PRIMARY_CONTAINER = "#00513A"
PRIMARY_DIM = "#003826"              # variação discreta para fundos
ON_PRIMARY = "#003826"
SECONDARY = "#B1CCBF"
SECONDARY_CONTAINER = "#334C42"
TERTIARY = "#86CFFA"                 # azul-céu
TERTIARY_CONTAINER = "#004C6B"
SUCCESS = "#8CF8C9"
SUCCESS_CONTAINER = "#00513A"
WARNING = "#FFD8A8"
WARNING_CONTAINER = "#493618"
ERROR = "#FFB4AB"
ERROR_CONTAINER = "#93000A"
ON_ERROR = "#690005"

TEXT = "#DFE4DF"                     # on-surface
ON_SURFACE = TEXT
MUTED = "#BFC9C3"                    # on-surface-variant

TABLE_HEADER = SURFACE_CONTAINER
CONSOLE = "#0A0F0C"                  # surface do console / gaveta de logs
LOG_BG = CONSOLE
TRANSPARENT = "#00000000"

# Aliases semânticos mantidos para compatibilidade com código antigo.
ACCENT = PRIMARY
ACCENT_DIM = PRIMARY_CONTAINER
ON_ACCENT = ON_PRIMARY
CARD_HOLDER = SURFACE_CONTAINER_HIGH
HEADER_BG = SURFACE
FOOTER_BG = CONSOLE

# Formas e tipografia expressivas.
RADIUS_CARD = 24
RADIUS_SMALL = 16
RADIUS_PILL = 999
FONT = "Google Sans Flex, Google Sans, Roboto, Noto Sans, Segoe UI, sans-serif"
MONO = "Consolas, 'Roboto Mono', monospace"

# Paleta do "dashboard v2" (aliases M3 para não quebrar imports antigos).
MODERN_BG = BG
MODERN_SURFACE = SURFACE
MODERN_CARD = SURFACE_CONTAINER_HIGH
MODERN_BORDER = BORDER
MODERN_PRIMARY = PRIMARY
MODERN_SUCCESS = SUCCESS
MODERN_WARNING = WARNING
MODERN_ERROR = ERROR
MODERN_TEXT = TEXT
MODERN_TEXT_SECONDARY = MUTED


# ---------------------------------------------------------------------------
# Helpers básicos
# ---------------------------------------------------------------------------
def _tonal_color(color: Optional[str], default: str) -> str:
    """Cor de container tonal correspondente a uma cor de conteúdo M3."""
    mapping = {
        PRIMARY: PRIMARY_CONTAINER,
        ACCENT: PRIMARY_CONTAINER,
        SECONDARY: SECONDARY_CONTAINER,
        TERTIARY: TERTIARY_CONTAINER,
        SUCCESS: SUCCESS_CONTAINER,
        WARNING: WARNING_CONTAINER,
        ERROR: ERROR_CONTAINER,
    }
    if not color:
        return default
    return mapping.get(color, default)


def glow_dot(color: str = PRIMARY, size: float = 8) -> ft.Container:
    """Ponto de status expressivo (mantém o nome usado pelas views antigas)."""
    return ft.Container(
        width=size,
        height=size,
        bgcolor=color,
        border_radius=size / 2,
        shadow=ft.BoxShadow(blur_radius=8, color=color),
    )


def tonal_icon_box(
    icon: Any,
    color: str = PRIMARY,
    container_color: Optional[str] = None,
    size: float = 46,
    icon_size: Optional[float] = None,
    **kwargs: Any,
) -> ft.Container:
    """Ícone dentro de um container tonal arredondado."""
    options: dict[str, Any] = {
        "width": size,
        "height": size,
        "bgcolor": container_color or _tonal_color(color, PRIMARY_CONTAINER),
        "border_radius": RADIUS_SMALL,
        "alignment": ft.Alignment(0, 0),
        "content": ft.Icon(icon, color=color, size=icon_size or size * 0.5),
        "animate_scale": 150,
    }
    options.update(kwargs)
    return ft.Container(**options)


class M3Chip(ft.Container):
    """Chip/pill M3 com estado selecionado e animação sutil."""

    def __init__(
        self,
        label: str,
        icon: Any = None,
        selected: bool = False,
        color: str = PRIMARY,
        on_click: Optional[Callable] = None,
        tooltip: Optional[str] = None,
        **kwargs: Any,
    ):
        self.chip_color = color
        self.selected = bool(selected)
        self._text = ft.Text(
            label,
            size=12,
            color=color if selected else MUTED,
            weight=ft.FontWeight.BOLD if selected else ft.FontWeight.NORMAL,
        )
        self._icon = ft.Icon(icon, size=15, color=color if selected else MUTED) if icon else None
        row = ft.Row(
            ([self._icon] if self._icon else []) + [self._text],
            spacing=6,
            tight=True,
        )
        options: dict[str, Any] = {
            "content": row,
            "padding": ft.Padding.symmetric(horizontal=14, vertical=7),
            "border_radius": RADIUS_PILL,
            "bgcolor": PRIMARY_CONTAINER if selected else SURFACE_CONTAINER,
            "border": ft.Border.all(1, BORDER if not selected else color),
            "on_click": on_click,
            "tooltip": tooltip,
            "ink": True,
            "animate_opacity": 150,
            "animate_scale": 120,
        }
        options.update(kwargs)
        super().__init__(**options)

    def set_selected(self, value: bool) -> None:
        self.selected = bool(value)
        color = self.chip_color
        self.bgcolor = PRIMARY_CONTAINER if self.selected else SURFACE_CONTAINER
        self.border = ft.Border.all(1, color if self.selected else BORDER)
        self._text.color = color if self.selected else MUTED
        self._text.weight = ft.FontWeight.BOLD if self.selected else ft.FontWeight.NORMAL
        if self._icon is not None:
            self._icon.color = color if self.selected else MUTED
        try:
            self.update()
        except Exception:
            pass


def chip(
    label: str,
    icon: Any = None,
    selected: bool = False,
    color: str = PRIMARY,
    on_click: Optional[Callable] = None,
    **kwargs: Any,
) -> M3Chip:
    """Fábrica de chips M3 (usada em filtros e ações rápidas)."""
    return M3Chip(label, icon=icon, selected=selected, color=color, on_click=on_click, **kwargs)


def m3_button_style(
    variant: str = "filled",
    color: Optional[str] = None,
    text_color: Optional[str] = None,
    padding: Optional[ft.Padding] = None,
    **kwargs: Any,
) -> ft.ButtonStyle:
    """ButtonStyle M3 em formato de pílula.

    Variantes: ``filled``, ``tonal``, ``outlined``, ``text`` e ``error``.
    """
    options: dict[str, Any] = {
        "shape": ft.RoundedRectangleBorder(radius=RADIUS_PILL),
        "padding": padding or ft.Padding.symmetric(horizontal=20, vertical=11),
        "animation_duration": 180,
    }
    if variant == "filled":
        options.update(bgcolor=color or PRIMARY, color=text_color or ON_PRIMARY)
    elif variant == "tonal":
        options.update(bgcolor=color or PRIMARY_CONTAINER, color=text_color or PRIMARY)
    elif variant == "outlined":
        options.update(
            bgcolor=color or TRANSPARENT,
            color=text_color or PRIMARY,
            side=ft.BorderSide(1, BORDER),
        )
    elif variant == "text":
        options.update(bgcolor=color or TRANSPARENT, color=text_color or PRIMARY)
    elif variant == "error":
        options.update(bgcolor=color or ERROR_CONTAINER, color=text_color or ERROR)
    else:
        options.update(bgcolor=color or PRIMARY, color=text_color or ON_PRIMARY)
    options.update(kwargs)
    return ft.ButtonStyle(**options)


def m3_card(
    content: ft.Control,
    *,
    padding: Any = 20,
    radius: float = RADIUS_CARD,
    border_color: Optional[str] = None,
    animate: bool = True,
    **kwargs: Any,
) -> ft.Container:
    """Card tonal M3 com cantos bem arredondados e animação leve."""
    options: dict[str, Any] = {
        "bgcolor": SURFACE_CONTAINER_HIGH,
        "border": ft.Border.all(1, border_color or BORDER),
        "border_radius": radius,
        "padding": padding,
    }
    if animate:
        options.update(animate_scale=180, animate_opacity=180)
    options.update(kwargs)
    return ft.Container(content=content, **options)


def glow_card(
    content: ft.Control,
    glow: str = PRIMARY,
    *,
    show_dot: bool = True,
    dot_size: float = 8,
    **kwargs: Any,
) -> ft.Container:
    """Card M3 com ponto tonal no canto (wrapper do helper antigo)."""
    options: dict[str, Any] = {
        "bgcolor": SURFACE_CONTAINER_HIGH,
        "border": ft.Border.all(1, BORDER),
        "border_radius": RADIUS_CARD,
        "padding": ft.Padding.all(18),
    }
    options.update(kwargs)

    children: list[ft.Control] = []
    if show_dot:
        children.append(ft.Row([glow_dot(glow, dot_size)], tight=True))
    children.append(content)
    return ft.Container(
        content=ft.Column(children, spacing=10, tight=True),
        animate_scale=180,
        **options,
    )


def card(content: ft.Control, **kwargs: Any) -> ft.Container:
    """Cartão padrão (compatível) com a nova superficialidade M3."""
    options: dict[str, Any] = {
        "bgcolor": SURFACE_CONTAINER_HIGH,
        "border": ft.Border.all(1, BORDER),
        "border_radius": RADIUS_SMALL,
        "padding": ft.Padding.all(16),
        "animate_scale": 180,
    }
    options.update(kwargs)
    return ft.Container(content=content, **options)


def section_header(
    text: str,
    subtitle: Optional[str] = None,
    icon: Any = None,
    color: Optional[str] = None,
    size: float = 28,
    **kwargs: Any,
) -> ft.Control:
    """Cabeçalho expressivo de seção (título grande + container tonal)."""
    heading = ft.Column(
        [
            ft.Text(
                text,
                size=size,
                weight=ft.FontWeight.BOLD,
                color=color or TEXT,
                font_family=FONT,
            ),
            ft.Text(subtitle, size=12, color=MUTED, font_family=FONT) if subtitle else ft.Container(height=0),
        ],
        spacing=2,
        tight=True,
        expand=True,
    )
    children: list[ft.Control] = []
    if icon is not None:
        children.append(tonal_icon_box(icon, color=color or PRIMARY))
    children.append(heading)
    return ft.Row(children, spacing=14, vertical_alignment=ft.CrossAxisAlignment.CENTER, **kwargs)


def section_title(text: str, **kwargs: Any) -> ft.Control:
    """Título de seção dentro de um cartão (compatível, agora expressivo)."""
    options: dict[str, Any] = {"size": 18}
    options.update(kwargs)
    return section_header(text, **options)


def primary_button(
    text: str,
    on_click: Optional[Callable] = None,
    icon: Any = None,
    **kwargs: Any,
) -> ft.Button:
    """Botão de ação principal (ft.Button, não ElevatedButton)."""
    style = kwargs.pop("style", None) or m3_button_style("filled")
    options: dict[str, Any] = {"style": style}
    options.update(kwargs)
    return ft.Button(content=text, icon=icon, on_click=on_click, **options)


def ghost_button(
    text: str,
    on_click: Optional[Callable] = None,
    icon: Any = None,
    **kwargs: Any,
) -> ft.Button:
    """Botão tonal (primary container sobre fundo escuro)."""
    style = kwargs.pop("style", None) or m3_button_style("tonal")
    options: dict[str, Any] = {"style": style}
    options.update(kwargs)
    return ft.Button(content=text, icon=icon, on_click=on_click, **options)


def outlined_button(
    text: str,
    on_click: Optional[Callable] = None,
    icon: Any = None,
    **kwargs: Any,
) -> ft.OutlinedButton:
    """Botão secundário com borda tonal."""
    style = kwargs.pop("style", None) or m3_button_style("outlined")
    return ft.OutlinedButton(content=text, icon=icon, on_click=on_click, style=style, **kwargs)


def text_button(
    text: str,
    on_click: Optional[Callable] = None,
    icon: Any = None,
    **kwargs: Any,
) -> ft.TextButton:
    """Botão de texto para ações leves."""
    style = kwargs.pop("style", None) or m3_button_style("text")
    return ft.TextButton(content=text, icon=icon, on_click=on_click, style=style, **kwargs)


def status_badge(text: str, color: Optional[str] = None, **kwargs: Any) -> ft.Container:
    """Chip tonal de status (OK/Faltando/etc.)."""
    badge_color = color or MUTED
    options: dict[str, Any] = {
        "bgcolor": _tonal_color(badge_color, SURFACE_CONTAINER),
        "border": ft.Border.all(1, BORDER),
        "border_radius": RADIUS_PILL,
        "padding": ft.Padding.symmetric(horizontal=12, vertical=5),
    }
    options.update(kwargs)
    return ft.Container(
        content=ft.Row(
            [
                glow_dot(badge_color, 7),
                ft.Text(text, size=12, color=badge_color, weight=ft.FontWeight.BOLD),
            ],
            spacing=7,
            tight=True,
        ),
        **options,
    )


def input_field(
    label: str,
    value: Optional[str] = None,
    **kwargs: Any,
) -> ft.TextField:
    """Campo de texto M3 (container tonal com borda suave)."""
    options: dict[str, Any] = {
        "label": label,
        "value": value or "",
        "color": TEXT,
        "filled": True,
        "fill_color": SURFACE_CONTAINER_HIGH,
        "border_color": BORDER,
        "focused_border_color": PRIMARY,
        "border_radius": RADIUS_SMALL,
        "text_size": 13,
    }
    options.update(kwargs)
    return ft.TextField(**options)


def divider(**kwargs: Any) -> ft.Divider:
    """Separador horizontal tonal."""
    options: dict[str, Any] = {"height": 1, "color": BORDER}
    options.update(kwargs)
    return ft.Divider(**options)


def page_title(text: str, subtitle: Optional[str] = None) -> ft.Control:
    """Cabeçalho expressivo de uma view."""
    return section_header(text, subtitle, icon=ft.Icons.AUTO_AWESOME, size=30)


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


def data_grid(
    columns: list[ft.DataColumn],
    rows: list[ft.DataRow],
    **kwargs: Any,
) -> ft.DataTable:
    """Tabela estilo DataGrid (Flet 1.1.4 não expõe ``ft.DataGrid``)."""
    options: dict[str, Any] = {
        "columns": columns,
        "rows": rows,
        "heading_row_color": TABLE_HEADER,
        "heading_row_height": 42,
        "heading_text_style": ft.TextStyle(
            color=PRIMARY, size=12, weight=ft.FontWeight.BOLD
        ),
        "data_row_color": SURFACE_CONTAINER_HIGH,
        "data_text_style": ft.TextStyle(color=TEXT, size=12),
        "divider_thickness": 1,
        "column_spacing": 14,
        "horizontal_lines": ft.BorderSide(1, BORDER),
        "vertical_lines": ft.BorderSide(1, BORDER),
        "border": ft.Border.all(1, BORDER),
        "border_radius": RADIUS_SMALL,
    }
    options.update(kwargs)
    return ft.DataTable(**options)
