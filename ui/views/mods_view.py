"""Container da aba Mods: sub-abas sobre tweaks, patching e build."""
from __future__ import annotations

from typing import Dict

import flet as ft

from ui.components.header import GROUP_VIEWS
from ui.theme import PRIMARY, chip
from ui.views.base_view import BaseView


class ModsView(BaseView):
    view_key = "mods"
    keys = GROUP_VIEWS["mods"]
    labels = ("tweaks", "patching", "build")
    icons = (
        ft.Icons.CLEANING_SERVICES_OUTLINED,
        ft.Icons.SECURITY_OUTLINED,
        ft.Icons.BUILD_OUTLINED,
    )

    def __init__(self, state, views: Dict[str, BaseView]):
        super().__init__(state)
        self.views = views

    def selected_key(self) -> str:
        key = self.state.current_view
        return key if key in self.keys else self.keys[0]

    def build(self) -> ft.Control:
        selected = self.selected_key()
        nav = []
        for key, label_key, icon in zip(self.keys, self.labels, self.icons):
            nav.append(
                chip(
                    self.t(f"nav.{label_key}"),
                    icon=icon,
                    selected=key == selected,
                    color=PRIMARY,
                    on_click=lambda _e, k=key: self.state.navigate(k),
                )
            )
        sub = self.views[selected]
        return ft.Column(
            [
                ft.Row(nav, wrap=True, spacing=8),
                ft.Container(content=sub.build(), expand=True),
            ],
            expand=True,
            spacing=8,
        )

    def on_show(self) -> None:
        view = self.views.get(self.selected_key())
        if view is not None:
            view.on_show()
