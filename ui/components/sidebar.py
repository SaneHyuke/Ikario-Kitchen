"""NavigationRail principal com seletor rápido de projeto."""
from __future__ import annotations

from typing import Callable, List, Optional, Tuple

import flet as ft

from ui.state import AppState
from ui.theme import PRIMARY_CONTAINER, SURFACE_CONTAINER_HIGH


class Sidebar(ft.NavigationRail):
    """Barra de navegação lateral com 9 destinos e seletor de projeto."""

    DESTINATIONS: List[Tuple[str, object, object, str]] = [
        ("dashboard", ft.Icons.DASHBOARD_OUTLINED, ft.Icons.DASHBOARD, "nav.dashboard"),
        ("extractor", ft.Icons.FOLDER_ZIP_OUTLINED, ft.Icons.FOLDER_ZIP, "nav.extractor"),
        ("partitions", ft.Icons.STORAGE_OUTLINED, ft.Icons.STORAGE, "nav.partitions"),
        ("super", ft.Icons.LAYERS_OUTLINED, ft.Icons.LAYERS, "nav.super"),
        ("boot", ft.Icons.MEMORY_OUTLINED, ft.Icons.MEMORY, "nav.boot"),
        ("tweaks", ft.Icons.CLEANING_SERVICES_OUTLINED, ft.Icons.CLEANING_SERVICES, "nav.tweaks"),
        ("patching", ft.Icons.SECURITY_OUTLINED, ft.Icons.SECURITY, "nav.patching"),
        ("build", ft.Icons.BUILD_OUTLINED, ft.Icons.BUILD, "nav.build"),
        ("settings", ft.Icons.SETTINGS_OUTLINED, ft.Icons.SETTINGS, "nav.settings"),
    ]

    def __init__(
        self,
        state: AppState,
        on_change: Optional[Callable[[str], None]] = None,
        on_project: Optional[Callable[[str], None]] = None,
        **kwargs,
    ):
        self.state = state
        self.on_view_change = on_change
        self.on_project_change = on_project
        self.keys = [item[0] for item in self.DESTINATIONS]

        self.project_selector = ft.Dropdown(
            label=self.state.t("header.project"),
            width=190,
            value=None,
            options=[],
            on_select=self._project_selected,
        )

        options: dict = {
            "destinations": [
                ft.NavigationRailDestination(
                    icon=icon,
                    selected_icon=selected_icon,
                    label=self.state.t(label_key),
                )
                for _, icon, selected_icon, label_key in self.DESTINATIONS
            ],
            "selected_index": 0,
            "label_type": ft.NavigationRailLabelType.ALL,
            "min_width": 96,
            "min_extended_width": 220,
            "extended": False,
            "bgcolor": SURFACE_CONTAINER_HIGH,
            "indicator_color": PRIMARY_CONTAINER,
            "leading": self.project_selector,
            "on_change": self._rail_changed,
        }
        options.update(kwargs)
        super().__init__(**options)
        self.refresh_projects()

    def _rail_changed(self, e) -> None:
        index = e.control.selected_index
        if index is None or not (0 <= index < len(self.keys)):
            return
        key = self.keys[index]
        self.state.current_view = key
        if self.on_view_change:
            self.on_view_change(key)

    def _project_selected(self, e) -> None:
        name = e.control.value
        if not name:
            return
        self.state.load_project(name)
        if self.on_project_change:
            self.on_project_change(name)

    def select(self, key: str) -> None:
        if key in self.keys:
            self.selected_index = self.keys.index(key)

    def refresh_projects(self) -> None:
        names = [p.name for p in self.state.projects]
        self.project_selector.options = [ft.dropdown.Option(name) for name in names]
        current = self.state.current_project.name if self.state.current_project else None
        self.project_selector.value = current if current in names else (names[0] if names else None)
        try:
            self.project_selector.update()
        except Exception:
            pass
