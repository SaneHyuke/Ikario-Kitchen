"""Barra lateral de navegação principal no estilo MIO Kitchen.

Seis grupos: Início, Projeto, Modificar, Construir, Scripts e Configurações.
Implementada como Column de itens (evita o NavigationRail, que quebra no
Flet 1.1.4 desktop em certas composições). Em telas estreitas os rótulos
são ocultados.
"""
from __future__ import annotations

from typing import Callable, List, Optional, Tuple

import flet as ft

from ui.state import AppState
from ui.theme import (
    MUTED,
    PRIMARY,
    PRIMARY_CONTAINER,
    SURFACE,
    SURFACE_CONTAINER_HIGH,
    TEXT,
)


class Sidebar(ft.Container):
    """Sidebar MIO-like com itens selecionáveis."""

    DESTINATIONS: List[Tuple[str, object, object, str]] = [
        ("start", ft.Icons.HOME_OUTLINED, ft.Icons.HOME, "nav.tab_start"),
        ("project", ft.Icons.FOLDER_OPEN_OUTLINED, ft.Icons.FOLDER_OPEN, "nav.tab_project"),
        ("modify", ft.Icons.TUNE_OUTLINED, ft.Icons.TUNE, "nav.tab_modify"),
        ("compile", ft.Icons.BUILD_OUTLINED, ft.Icons.BUILD, "nav.tab_build"),
        ("scripts", ft.Icons.CODE_OUTLINED, ft.Icons.CODE, "nav.tab_scripts"),
        ("settings", ft.Icons.SETTINGS_OUTLINED, ft.Icons.SETTINGS, "nav.tab_settings"),
    ]

    def __init__(
        self,
        state: AppState,
        on_change: Optional[Callable[[str], None]] = None,
        icons_only: bool = False,
        **kwargs,
    ):
        self.state = state
        self.on_group_change = on_change
        self.keys = [item[0] for item in self.DESTINATIONS]
        self.icons_only = icons_only
        self.selected_index = 0
        self._icons: dict[str, ft.Icon] = {}
        self._labels: dict[str, ft.Text] = {}
        self._items: dict[str, ft.Container] = {}

        items = []
        for key, icon, selected_icon, label_key in self.DESTINATIONS:
            icon_control = ft.Icon(icon, color=MUTED, size=22)
            label_control = ft.Text(
                state.t(label_key),
                color=MUTED,
                size=13,
                visible=not icons_only,
            )
            self._icons[key] = icon_control
            self._labels[key] = label_control
            item = ft.Container(
                content=ft.Row([icon_control, label_control], spacing=12, tight=True),
                padding=ft.Padding.symmetric(horizontal=14, vertical=12),
                border_radius=16,
                ink=True,
                on_click=lambda _e, k=key: self._select_click(k),
            )
            self._items[key] = item
            items.append(item)

        column = ft.Column(items, spacing=4)
        super().__init__(
            width=72 if icons_only else 200,
            bgcolor=SURFACE,
            padding=ft.Padding.symmetric(horizontal=8, vertical=12),
            content=column,
            **kwargs,
        )
        self._apply_selection()

    # ---------------- eventos ----------------
    def _select_click(self, key: str) -> None:
        self.selected_index = self.keys.index(key)
        self._apply_selection()
        if self.on_group_change:
            self.on_group_change(key)

    def _apply_selection(self) -> None:
        for index, key in enumerate(self.keys):
            selected = index == self.selected_index
            item = self._items.get(key)
            icon = self._icons.get(key)
            label = self._labels.get(key)
            if item is not None:
                item.bgcolor = PRIMARY_CONTAINER if selected else "transparent"
                item.border = ft.Border.all(1, PRIMARY if selected else "transparent")
            if icon is not None:
                icon.color = PRIMARY if selected else MUTED
                icon.name = self.DESTINATIONS[index][2] if selected else self.DESTINATIONS[index][1]
            if label is not None:
                label.color = TEXT if selected else MUTED
                label.weight = ft.FontWeight.BOLD if selected else ft.FontWeight.NORMAL
        try:
            self.update()
        except Exception:
            pass

    def select(self, group_key: str) -> None:
        if group_key in self.keys:
            self.selected_index = self.keys.index(group_key)
            self._apply_selection()

    def set_icons_only(self, icons_only: bool) -> None:
        self.icons_only = icons_only
        self.width = 72 if icons_only else 200
        for label in self._labels.values():
            label.visible = not icons_only
        try:
            self.update()
        except Exception:
            pass
