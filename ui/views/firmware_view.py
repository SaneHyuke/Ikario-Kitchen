"""Container da aba Firmware: sub-abas sobre as views de extração/boot."""
from __future__ import annotations

from typing import Dict

import flet as ft

from ui.components.header import GROUP_VIEWS
from ui.theme import ACCENT, MUTED, SURFACE, TRANSPARENT
from ui.views.base_view import BaseView


class FirmwareView(BaseView):
    view_key = "firmware"
    keys = GROUP_VIEWS["firmware"]
    labels = ("extractor", "partitions", "super", "boot")
    icons = (
        ft.Icons.FOLDER_ZIP_OUTLINED,
        ft.Icons.STORAGE_OUTLINED,
        ft.Icons.LAYERS_OUTLINED,
        ft.Icons.MEMORY_OUTLINED,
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
                    border=ft.Border(bottom=ft.BorderSide(1, SURFACE)),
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
