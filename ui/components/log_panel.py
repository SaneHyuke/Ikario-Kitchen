from __future__ import annotations

import flet as ft


class LogPanel:
    def __init__(self, title: str = "Logs", on_export=None, on_clear=None, export_label: str = "Exportar log", clear_label: str = "Limpar"):
        self.list_view = ft.ListView(expand=True, spacing=2, auto_scroll=True)
        self.title = title
        self.on_export = on_export
        self.on_clear = on_clear
        self.export_label = export_label
        self.clear_label = clear_label
        self.container = self._build()

    def _build(self) -> ft.Container:
        return ft.Container(
            bgcolor="#151515",
            border=ft.Border.all(1, "#2A2A2A"),
            border_radius=10,
            padding=10,
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Text(self.title, weight=ft.FontWeight.BOLD),
                            ft.Row(
                                [
                                    ft.TextButton(self.export_label, on_click=self._export),
                                    ft.TextButton(self.clear_label, on_click=self._clear),
                                ],
                                spacing=0,
                            ),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    ft.Container(
                        bgcolor="#0E0E0E",
                        border_radius=8,
                        padding=8,
                        height=180,
                        content=self.list_view,
                    ),
                ],
                spacing=8,
            ),
        )

    def log(self, message: str) -> None:
        self.list_view.controls.append(
            ft.Text(message, size=12, font_family="Consolas", selectable=True, color="#D6D6D6")
        )
        # keep bounded
        if len(self.list_view.controls) > 1500:
            del self.list_view.controls[:200]

    def clear(self) -> None:
        self.list_view.controls.clear()

    def _clear(self, e):
        self.clear()
        if self.on_clear:
            self.on_clear()
        self.list_view.update()

    async def _export(self, e):
        if self.on_export:
            res = self.on_export()
            if hasattr(res, '__await__'):
                await res
