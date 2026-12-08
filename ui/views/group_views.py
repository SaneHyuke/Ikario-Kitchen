"""Containers de grupo com sub-abas (estilo MIO/CRB).

Cada grupo agrupa views existentes do core sem alterar sua implementação.
"""
from __future__ import annotations

from typing import Dict, Tuple

import flet as ft

from ui.state import AppState
from ui.theme import ACCENT, chip
from ui.views.base_view import BaseView


class SubTabGroupView(BaseView):
    """Container genérico: chips de sub-abas + view selecionada."""

    view_key = ""
    keys: Tuple[str, ...] = ()
    labels: Tuple[str, ...] = ()
    icons: Tuple[object, ...] = ()

    def __init__(self, state: AppState, views: Dict[str, BaseView]):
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
                    color=ACCENT,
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


class ModifyGroupView(SubTabGroupView):
    view_key = "modify"
    keys = ("tweaks", "patching")
    labels = ("tweaks", "patching")
    icons = (ft.Icons.CLEANING_SERVICES_OUTLINED, ft.Icons.SECURITY_OUTLINED)


class CompileGroupView(SubTabGroupView):
    view_key = "compile"
    keys = ("build", "boot")
    labels = ("build", "boot")
    icons = (ft.Icons.BUILD_OUTLINED, ft.Icons.MEMORY_OUTLINED)
