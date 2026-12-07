"""Console de logs com filtro por nível, auto-scroll e exportação."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Callable, List, Optional

import flet as ft

from ui.state import AppState
from ui.theme import BORDER, ERROR, LOG_BG, MUTED, SUCCESS, TEXT, WARNING, section_title

_LEVEL_RE = re.compile(r"\|\s*(DEBUG|INFO|WARNING|WARN|ERROR|CRITICAL)\s*\|", re.IGNORECASE)
_LEVEL_COLORS = {
    "DEBUG": MUTED,
    "INFO": TEXT,
    "WARN": WARNING,
    "ERROR": ERROR,
}


def _level_of(line: str) -> str:
    match = _LEVEL_RE.search(line)
    if not match:
        return "INFO"
    token = match.group(1).upper()
    if token in ("WARNING", "WARN"):
        return "WARN"
    if token in ("ERROR", "CRITICAL"):
        return "ERROR"
    return token


class LogConsole:
    """Painel de logs reutilizável, ligado ao logger do core via AppState."""

    def __init__(
        self,
        state: AppState,
        on_export: Optional[Callable] = None,
        height: int = 190,
    ):
        self.state = state
        self.on_export = on_export
        self.level = "ALL"
        self.list_view = ft.ListView(expand=True, spacing=2, auto_scroll=True, scroll=ft.ScrollMode.AUTO)
        self.filter = ft.Dropdown(
            label=state.t("log.filter"),
            width=140,
            value="ALL",
            options=[
                ft.dropdown.Option("ALL", text=state.t("log.all")),
                ft.dropdown.Option("INFO", text=state.t("log.info")),
                ft.dropdown.Option("WARN", text=state.t("log.warn")),
                ft.dropdown.Option("ERROR", text=state.t("log.error")),
            ],
            on_select=self._on_filter,
        )
        self.counter = ft.Text("", size=11, color=MUTED)
        self.height = height
        self.container = self._build()
        self.state.add_log_listener(self.append)
        for line in list(self.state.logs):
            self._append_line(line, update=False)
        self._update_counter()

    # ---------------- UI ----------------
    def _build(self) -> ft.Container:
        header = ft.Row(
            [
                ft.Row([ft.Icon(ft.Icons.TERMINAL, color=SUCCESS, size=17), section_title(self.state.t("log.title"))], spacing=8),
                ft.Row(
                    [
                        self.counter,
                        self.filter,
                        ft.TextButton(self.state.t("log.clear"), icon=ft.Icons.DELETE_OUTLINE, on_click=self._clear),
                        ft.TextButton(self.state.t("log.export"), icon=ft.Icons.FILE_DOWNLOAD, on_click=self._export_clicked),
                    ],
                    spacing=8,
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            wrap=True,
        )
        return ft.Container(
            bgcolor=CARD_HOLDER,
            border=ft.Border.all(1, BORDER),
            border_radius=10,
            padding=10,
            content=ft.Column(
                [
                    header,
                    ft.Container(
                        bgcolor=LOG_BG,
                        border=ft.Border.all(1, BORDER),
                        border_radius=8,
                        padding=8,
                        height=self.height,
                        content=self.list_view,
                    ),
                ],
                spacing=6,
            ),
        )

    # ---------------- dados ----------------
    def _visible(self, level: str) -> bool:
        if self.level == "ALL":
            return True
        if self.level == "INFO":
            return level in ("INFO", "DEBUG")
        return level == self.level

    def _append_line(self, line: str, update: bool = True) -> None:
        level = _level_of(line)
        if not self._visible(level):
            return
        self.list_view.controls.append(
            ft.Text(line, size=11, font_family="Consolas", selectable=True, color=_LEVEL_COLORS.get(level, TEXT))
        )
        if len(self.list_view.controls) > 1500:
            del self.list_view.controls[:200]
        if update:
            self._update_counter()
            self._safe_update()

    def append(self, line: str) -> None:
        self._append_line(line)

    def _update_counter(self) -> None:
        self.counter.value = f"{len(self.list_view.controls)} {self.state.t('log.lines')}"
        try:
            self.counter.update()
        except Exception:
            pass

    def _safe_update(self) -> None:
        if self.state.page is None:
            return
        try:
            self.state.page.update()
        except Exception:
            pass

    def clear(self) -> None:
        self.list_view.controls.clear()
        self._update_counter()
        self._safe_update()

    def _clear(self, e) -> None:
        self.clear()

    def _on_filter(self, e) -> None:
        self.level = e.control.value or "ALL"
        self.list_view.controls.clear()
        for line in list(self.state.logs):
            self._append_line(line, update=False)
        self._update_counter()
        self._safe_update()

    async def _export_clicked(self, e) -> None:
        if self.on_export is not None:
            result = self.on_export(list(self.state.logs))
            if hasattr(result, "__await__"):
                await result
            return
        await self._default_export()

    async def _default_export(self) -> None:
        picker: Optional[ft.FilePicker] = self.state.pickers.get("save")
        if picker is None:
            self.state.toast(self.state.t("log.export_unavailable"))
            return
        path = await picker.save_file(file_name="ikario-kitchen.log", dialog_title=self.state.t("log.export"))
        if not path:
            return
        try:
            Path(path).write_text("\n".join(self.state.logs), encoding="utf-8")
            self.state.toast(f"{self.state.t('log.exported')}: {path}")
            self.state.log_line(f"Log exportado: {path}")
        except Exception as exc:
            self.state.toast(str(exc))
            self.state.log_line(str(exc), 40)

    def dispose(self) -> None:
        self.state.remove_log_listener(self.append)


CARD_HOLDER = "#151515"
