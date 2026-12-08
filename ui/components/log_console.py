"""Console de logs HUD: painel inferior recolhível + gaveta modal (mobile).

Mantém filtro ALL/INFO/WARN/ERROR, auto-scroll, contador, limpar e exportar.
"""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

import flet as ft

from ui.state import AppState
from ui.theme import (
    ACCENT,
    BORDER,
    CONSOLE,
    ERROR,
    MUTED,
    SUCCESS,
    SURFACE,
    TEXT,
    WARNING,
    section_title,
)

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


def _show_dialog(page, dialog: ft.AlertDialog) -> None:
    if page is None:
        return
    for method in ("open", "show_dialog"):
        try:
            getattr(page, method)(dialog)
            return
        except Exception:
            continue
    try:
        dialog.open = True
        page.update()
    except Exception:
        pass


class LogConsole:
    """Painel de logs ligado ao logger do core via ``AppState``."""

    def __init__(
        self,
        state: AppState,
        on_export: Optional[Callable] = None,
        height: int = 160,
        expanded: bool = False,
    ):
        self.state = state
        self.on_export = on_export
        self.level = "ALL"
        self.height = height
        self.expanded = expanded

        self.list_view = ft.ListView(expand=True, spacing=2, auto_scroll=True, scroll=ft.ScrollMode.AUTO)
        self.drawer_list = ft.ListView(expand=True, spacing=3, auto_scroll=True, scroll=ft.ScrollMode.AUTO)

        self.filter = self._filter_dropdown()
        self.drawer_filter = self._filter_dropdown()
        self.counter = ft.Text("", size=10, color=MUTED)
        self.drawer_counter = ft.Text("", size=10, color=MUTED)

        self.toggle_button = ft.IconButton(
            icon=ft.Icons.KEYBOARD_ARROW_UP,
            icon_color=ACCENT,
            tooltip=state.t("log.expand"),
            on_click=lambda _e: self.toggle(),
        )

        self.logs_area = ft.Container(
            bgcolor=CONSOLE,
            border=ft.Border.all(1, BORDER),
            border_radius=6,
            padding=ft.Padding.all(7),
            height=self.height,
            content=self.list_view,
            visible=self.expanded,
        )

        self.container = self._build_panel()
        self.drawer = self._build_drawer()
        self._apply_height()

        state.add_log_listener(self.append)
        for line in list(state.logs):
            self._append_line(line, update=False)
        self._update_counters()

    # ---------------- filtro ----------------
    def _filter_dropdown(self) -> ft.Dropdown:
        return ft.Dropdown(
            label=self.state.t("log.filter"),
            value="ALL",
            width=112,
            dense=True,
            text_size=11,
            color=TEXT,
            filled=True,
            fill_color=SURFACE,
            border_color=BORDER,
            focused_border_color=ACCENT,
            options=[
                ft.dropdown.Option("ALL", text=self.state.t("log.all")),
                ft.dropdown.Option("INFO", text=self.state.t("log.info")),
                ft.dropdown.Option("WARN", text=self.state.t("log.warn")),
                ft.dropdown.Option("ERROR", text=self.state.t("log.error")),
            ],
            on_select=self._on_filter,
        )

    # ---------------- UI ----------------
    def _build_panel(self) -> ft.Container:
        header = ft.Row(
            [
                ft.Row(
                    [
                        ft.Icon(ft.Icons.TERMINAL, color=SUCCESS, size=15),
                        section_title(self.state.t("log.title")),
                        self.counter,
                    ],
                    spacing=8,
                    tight=True,
                ),
                ft.Row(
                    [
                        self.filter,
                        ft.TextButton(
                            self.state.t("log.clear"),
                            icon=ft.Icons.DELETE_OUTLINE,
                            on_click=self._clear,
                            style=ft.ButtonStyle(color=MUTED),
                        ),
                        ft.TextButton(
                            self.state.t("log.export"),
                            icon=ft.Icons.FILE_DOWNLOAD,
                            on_click=self._export_clicked,
                            style=ft.ButtonStyle(color=MUTED),
                        ),
                        self.toggle_button,
                    ],
                    spacing=4,
                    wrap=True,
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            wrap=True,
        )
        return ft.Container(
            bgcolor=SURFACE,
            border=ft.Border(top=ft.BorderSide(1, BORDER)),
            padding=ft.Padding.symmetric(horizontal=12, vertical=4),
            content=ft.Column([header, self.logs_area], spacing=4),
        )

    def _build_drawer(self) -> ft.AlertDialog:
        close_button = ft.IconButton(
            icon=ft.Icons.CLOSE,
            icon_color=ACCENT,
            tooltip=self.state.t("log.close"),
            on_click=self.close_drawer,
        )
        content = ft.Container(
            bgcolor=CONSOLE,
            border=ft.Border.all(1, BORDER),
            border_radius=10,
            padding=10,
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.Row(
                                [
                                    ft.Icon(ft.Icons.TERMINAL, color=SUCCESS, size=16),
                                    ft.Text(self.state.t("log.title_drawer"), color=TEXT, weight=ft.FontWeight.BOLD),
                                    self.drawer_counter,
                                ],
                                spacing=8,
                                tight=True,
                            ),
                            close_button,
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                    ),
                    ft.Row(
                        [
                            self.drawer_filter,
                            ft.TextButton(
                                self.state.t("log.clear"),
                                icon=ft.Icons.DELETE_OUTLINE,
                                on_click=self._clear,
                                style=ft.ButtonStyle(color=MUTED),
                            ),
                            ft.TextButton(
                                self.state.t("log.export"),
                                icon=ft.Icons.FILE_DOWNLOAD,
                                on_click=self._export_clicked,
                                style=ft.ButtonStyle(color=MUTED),
                            ),
                        ],
                        spacing=4,
                        wrap=True,
                    ),
                    ft.Container(
                        bgcolor="#070C13",
                        border=ft.Border.all(1, BORDER),
                        border_radius=6,
                        padding=8,
                        height=420,
                        content=self.drawer_list,
                    ),
                ],
                spacing=8,
                tight=True,
            ),
        )
        return ft.AlertDialog(
            modal=True,
            bgcolor=CONSOLE,
            alignment=ft.Alignment(0, 0),
            content=content,
            actions=[ft.TextButton(self.state.t("log.close"), on_click=self.close_drawer)],
        )

    def _apply_height(self) -> None:
        self.container.height = 46 + self.height + 16 if self.expanded else 46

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
        color = _LEVEL_COLORS.get(level, TEXT)
        # Cada ListView precisa de seus próprios controles (um controle Flet
        # pertence a um único pai), por isso criamos duas instâncias.
        for view in (self.list_view, self.drawer_list):
            view.controls.append(
                ft.Text(line, size=11, font_family="Consolas", selectable=True, color=color)
            )
            if len(view.controls) > 1500:
                del view.controls[:200]
        if update:
            self._update_counters()
            self._safe_update()

    def append(self, line: str) -> None:
        self._append_line(line)

    def _update_counters(self) -> None:
        value = f"{len(self.list_view.controls)} {self.state.t('log.lines')}"
        self.counter.value = value
        self.drawer_counter.value = value
        for control in (self.counter, self.drawer_counter):
            try:
                control.update()
            except Exception:
                pass

    def _safe_update(self) -> None:
        if self.state.page is None:
            return
        try:
            self.state.page.update()
        except Exception:
            pass

    # ---------------- ações ----------------
    def toggle(self, _e=None) -> None:
        self.set_expanded(not self.expanded)

    def set_expanded(self, value: bool) -> None:
        self.expanded = bool(value)
        self.logs_area.visible = self.expanded
        self.toggle_button.icon = ft.Icons.KEYBOARD_ARROW_DOWN if self.expanded else ft.Icons.KEYBOARD_ARROW_UP
        self.toggle_button.tooltip = self.state.t("log.collapse") if self.expanded else self.state.t("log.expand")
        self._apply_height()
        if self.expanded:
            self.state.mark_logs_read()
        self._safe_update()

    def open_drawer(self, _e=None) -> None:
        """Abre a gaveta escura de logs (usada em telas estreitas)."""
        self.state.mark_logs_read()
        _show_dialog(self.state.page, self.drawer)

    def close_drawer(self, _e=None) -> None:
        page = self.state.page
        if page is None:
            return
        for method in ("pop_dialog", "close_dialog"):
            try:
                getattr(page, method)(self.drawer)
                return
            except Exception:
                continue
        try:
            self.drawer.open = False
            page.update()
        except Exception:
            pass

    def clear(self) -> None:
        self.list_view.controls.clear()
        self.drawer_list.controls.clear()
        self._update_counters()
        self._safe_update()

    def _clear(self, _e=None) -> None:
        self.clear()

    def _on_filter(self, e) -> None:
        self.level = e.control.value or "ALL"
        for control in (self.filter, self.drawer_filter):
            control.value = self.level
        self.list_view.controls.clear()
        self.drawer_list.controls.clear()
        for line in list(self.state.logs):
            self._append_line(line, update=False)
        self._update_counters()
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
        try:
            path = await picker.save_file(file_name="ikario-kitchen.log", dialog_title=self.state.t("log.export"))
        except Exception as exc:
            self.state.toast(str(exc))
            return
        if not path:
            return
        try:
            # Use ordered unique lines: logger buffer first, then anything
            # currently rendered in the console (covers filtered/cleared views).
            lines: list[str] = []
            seen: set[str] = set()
            for source in (
                list(self.state.logs),
                [c.value for c in self.list_view.controls if isinstance(c, ft.Text)],
                [c.value for c in self.drawer_list.controls if isinstance(c, ft.Text)],
            ):
                for line in source:
                    if line not in seen:
                        seen.add(line)
                        lines.append(line)
            header = f"Ikario Kitchen - Log exportado em {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
            content = header + "\n" + ("\n".join(lines) if lines else "(nenhuma linha registrada)")
            Path(path).write_text(content + "\n", encoding="utf-8")
            self.state.toast(f"{self.state.t('log.exported')}: {path}")
            self.state.log_line(f"Log exportado: {path} ({len(lines)} linhas)")
        except Exception as exc:
            self.state.toast(str(exc))
            self.state.log_line(str(exc), 40)

    def dispose(self) -> None:
        self.state.remove_log_listener(self.append)


# Compatibilidade com versões anteriores deste módulo.
CARD_HOLDER = SURFACE
