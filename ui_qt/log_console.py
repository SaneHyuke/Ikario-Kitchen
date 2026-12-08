"""Collapsible log console panel for the Qt shell."""
from __future__ import annotations

import html
from pathlib import Path
from typing import List, Tuple

from PySide6.QtCore import Qt
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from . import theme
from .widgets import TonalIcon


def classify(line: str) -> str:
    """Best-effort level detection for free-form log lines."""
    upper = line.upper()
    if (
        "| ERROR" in upper
        or "[ERRO]" in upper
        or " ERRO:" in upper
        or "FAILED" in upper
        or "TRACEBACK" in upper
        or "EXCEPTION" in upper
    ):
        return "ERROR"
    if "| WARNING" in upper or "| WARN" in upper or "[WARN]" in upper or "AVISO" in upper:
        return "WARN"
    return "INFO"


LEVEL_COLORS = {
    "INFO": theme.ON_SURFACE,
    "WARN": theme.WARNING,
    "ERROR": theme.ERROR,
}


class LogConsole(QFrame):
    """Bottom drawer with filtering, auto-scroll, clear and export."""

    def __init__(self, state, expanded: bool = False, parent: QWidget | None = None):
        super().__init__(parent)
        self.state = state
        self.entries: List[Tuple[str, str]] = []
        self.expanded = bool(expanded)
        self.setObjectName("LogConsole")
        self.setMaximumHeight(320)

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 8, 12, 8)
        root.setSpacing(6)

        header = QHBoxLayout()
        header.setSpacing(8)
        header.addWidget(TonalIcon("⌘", theme.PRIMARY, 30))
        title = QLabel(state.t("log.title"))
        title.setObjectName("SectionTitle")
        header.addWidget(title)

        self.filter_box = QComboBox()
        for key, label_key in (
            ("ALL", "m3.filter_all"),
            ("INFO", "m3.filter_info"),
            ("WARN", "m3.filter_warn"),
            ("ERROR", "m3.filter_error"),
        ):
            self.filter_box.addItem(state.t(label_key), key)
        self.filter_box.setFixedWidth(120)
        self.filter_box.currentIndexChanged.connect(lambda _=0: self._rerender())
        header.addWidget(self.filter_box)

        self.autoscroll = QCheckBox(state.t("log.autoscroll"))
        self.autoscroll.setChecked(True)
        header.addWidget(self.autoscroll)

        self.counter = QLabel("0")
        self.counter.setObjectName("Muted")
        header.addWidget(self.counter)
        header.addStretch(1)

        self.clear_button = theme.make_button(state.t("log.clear"), "text")
        self.clear_button.clicked.connect(self.clear)
        header.addWidget(self.clear_button)
        self.export_button = theme.make_button(state.t("log.export"), "text")
        self.export_button.clicked.connect(self.export)
        header.addWidget(self.export_button)
        self.toggle_button = theme.make_button("⌄", "text")
        self.toggle_button.setFixedWidth(36)
        self.toggle_button.clicked.connect(self.toggle)
        header.addWidget(self.toggle_button)
        root.addLayout(header)

        self.view = QTextEdit()
        self.view.setObjectName("LogView")
        self.view.setReadOnly(True)
        self.view.setFont(theme.font(9, mono=True))
        self.view.setMinimumHeight(120)
        root.addWidget(self.view, 1)

        self._log_slot = self.append_line
        self.state.log_added.connect(self._log_slot)
        for line in list(self.state.logs):
            self.append_line(line, remember=False)
        self._apply_expanded()

    # ---------------- rendering ----------------
    def _visible(self, level: str) -> bool:
        selected = self.filter_box.currentData() or "ALL"
        return selected == "ALL" or selected == level

    def _entry_html(self, level: str, text: str) -> str:
        color = LEVEL_COLORS.get(level, theme.ON_SURFACE)
        return f'<span style="color:{color}; white-space:pre-wrap;">{html.escape(text)}</span>'

    def append_line(self, line: str, remember: bool = True) -> None:
        level = classify(line)
        if remember:
            self.entries.append((level, line))
        if self._visible(level):
            self.view.append(self._entry_html(level, line))
            if self.autoscroll.isChecked():
                self.view.moveCursor(QTextCursor.MoveOperation.End)
        self.counter.setText(str(len(self.entries)))

    def _rerender(self) -> None:
        self.view.clear()
        for level, line in self.entries:
            if self._visible(level):
                self.view.append(self._entry_html(level, line))
        if self.autoscroll.isChecked():
            self.view.moveCursor(QTextCursor.MoveOperation.End)

    # ---------------- actions ----------------
    def clear(self) -> None:
        self.entries.clear()
        self.view.clear()
        self.counter.setText("0")

    def export(self) -> None:
        default = str(Path.home() / "ikario-log.txt")
        path, _ = QFileDialog.getSaveFileName(
            self,
            self.state.t("log.export"),
            default,
            "Text (*.txt);;All files (*)",
        )
        if not path:
            return
        try:
            from datetime import datetime

            lines = list(self.state.logs)
            if not lines:
                lines = [text for _level, text in self.entries]
            header = f"Ikario Kitchen - Log exportado em {datetime.now():%Y-%m-%d %H:%M:%S}"
            body = "\n".join(lines) if lines else "(nenhuma linha registrada)"
            Path(path).write_text(header + "\n" + body + "\n", encoding="utf-8")
            self.state.toast(self.state.t("log.exported"))
        except Exception as exc:
            self.state.toast(str(exc))

    def toggle(self) -> None:
        self.expanded = not self.expanded
        self._apply_expanded()

    def set_expanded(self, expanded: bool) -> None:
        self.expanded = bool(expanded)
        self._apply_expanded()

    def _apply_expanded(self) -> None:
        self.view.setVisible(self.expanded)
        self.toggle_button.setText("⌄" if self.expanded else "⌃")

    def retranslate(self) -> None:
        self.clear_button.setText(self.state.t("log.clear"))
        self.export_button.setText(self.state.t("log.export"))
        labels = (
            ("ALL", "m3.filter_all"),
            ("INFO", "m3.filter_info"),
            ("WARN", "m3.filter_warn"),
            ("ERROR", "m3.filter_error"),
        )
        for index, (_key, label_key) in enumerate(labels):
            self.filter_box.setItemText(index, self.state.t(label_key))

    def dispose(self) -> None:
        try:
            self.state.log_added.disconnect(self._log_slot)
        except Exception:
            pass
