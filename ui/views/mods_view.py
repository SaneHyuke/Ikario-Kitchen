"""Container da aba Mods: sub-abas sobre tweaks, patching e build."""
from __future__ import annotations

from typing import Dict

import flet as ft

from ui.components.header import GROUP_VIEWS
from ui.theme import ACCENT, MUTED, TRANSPARENT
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
            active = key == selected
            nav.append(
                ft.Container(
                    content=ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.Icon(icon, color=ACCENT if active else MUTED, size=15),
                                    ft.Text(
                                        self.t(f"nav.{label_key}"),
                                        size=12,
                                        color=ACCENT if active else MUTED,
                                        weight=ft.FontWeight.BOLD if active else ft.FontWeight.NORMAL,
                                    ),
                                ],
                                spacing=6,
                                tight=True,
                            ),
                            ft.Container(height=2, bgcolor=ACCENT if active else TRANSPARENT),
                        ],
                        spacing=3,
                        tight=True,
                    ),
                    padding=ft.Padding.symmetric(horizontal=12, vertical=5),
                    on_click=lambda _e, k=key: self.state.navigate(k),
                )
            )
        sub = self.views[selected]
        return ft.Column(
            [
                ft.Row(nav, wrap=True, spacing=0),
                ft.Container(content=sub.build(), expand=True),
            ],
            expand=True,
            spacing=8,
        )

    def on_show(self) -> None:
        view = self.views.get(self.selected_key())
        if view is not None:
            view.on_show()
