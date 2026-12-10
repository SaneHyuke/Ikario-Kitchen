"""Anchored, collapsible log drawer (110px) for the Qt shell."""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import List, Tuple

from PySide6.QtCore import QRegularExpression
from PySide6.QtGui import QColor, QSyntaxHighlighter, QTextCharFormat
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from . import theme

HEADER_HEIGHT = 26
DRAWER_HEIGHT = 110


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

_TIMESTAMP = re.compile(r"^\d{2}:\d{2}:\d{2}")


class TimestampHighlighter(QSyntaxHighlighter):
    """Colours the HH:MM:SS prefix (and log level) in the console."""

    def __init__(self, document):
        super().__init__(document)
        stamp = QTextCharFormat()
        stamp.setForeground(QColor(theme.PRIMARY))
        self._rules = [
            (QRegularExpression(r"^\d{2}:\d{2}:\d{2}"), stamp),
        ]
        warn = QTextCharFormat()
        warn.setForeground(QColor(theme.WARNING))
        self._rules.append((QRegularExpression(r"\|\s*WARNING?\s*\|"), warn))
        error = QTextCharFormat()
        error.setForeground(QColor(theme.ERROR))
        self._rules.append((QRegularExpression(r"\|\s*ERROR\s*\|"), error))

    def highlightBlock(self, text: str) -> None:  # noqa: N802 - Qt override
        for expression, fmt in self._rules:
            match = expression.match(text)
            offset = 0
            while match.hasMatch() and not match.capturedLength() == 0:
                start = match.capturedStart()
                length = match.capturedLength()
                self.setFormat(start, length, fmt)
                offset = start + length
                match = expression.match(text, offset)


class LogDrawer(QFrame):
    """Fixed-height bottom console with a 26px header and a plain-text view."""

    def __init__(self, state, expanded: bool = True, parent: QWidget | None = None):
        super().__init__(parent)
        self.state = state
        self.entries: List[Tuple[str, str]] = []
        self.expanded = bool(expanded)
        self.setObjectName("LogDrawer")

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QWidget()
        header.setObjectName("LogHeader")
        header.setFixedHeight(HEADER_HEIGHT)
        head = QHBoxLayout(header)
        head.setContentsMargins(6, 0, 6, 0)
        head.setSpacing(4)

        self.toggle_button = theme.make_button("▼ Logs", "text")
        self.toggle_button.setFixedHeight(20)
        self.toggle_button.clicked.connect(self.toggle)
        head.addWidget(self.toggle_button)

        self.counter = QLabel("0")
        self.counter.setObjectName("Muted")
        self.counter.setStyleSheet("font-size: 10px;")
        head.addWidget(self.counter)
        head.addStretch(1)

        self.export_button = theme.make_button("⇩", "text")
        self.export_button.setObjectName("IconButton")
        self.export_button.setToolTip(state.t("log.export"))
        self.export_button.setFixedSize(22, 20)
        self.export_button.clicked.connect(self.export)
        head.addWidget(self.export_button)

        self.clear_button = theme.make_button(state.t("log.clear"), "text")
        self.clear_button.setFixedHeight(20)
        self.clear_button.clicked.connect(self.clear)
        head.addWidget(self.clear_button)
        root.addWidget(header)

        self.view = QPlainTextEdit()
        self.view.setObjectName("LogView")
        self.view.setReadOnly(True)
        self.view.setFrameShape(QFrame.Shape.NoFrame)
        self.view.setFont(theme.font(8.5, mono=True))
        self.view.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.view.setMinimumHeight(0)
        self._highlighter = TimestampHighlighter(self.view.document())
        root.addWidget(self.view, 1)

        self._log_slot = self.append_line
        self.state.log_added.connect(self._log_slot)
        for line in list(self.state.logs):
            self.append_line(line, remember=True)
        self._apply_expanded()

    # ---------------- rendering ----------------
    def append_line(self, line: str, remember: bool = True) -> None:
        if remember:
            self.entries.append((classify(line), line))
        self.view.appendPlainText(line)
        if self.entries:
            self.counter.setText(str(len(self.entries)))
        bar = self.view.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _rerender(self) -> None:
        self.view.clear()
        for _level, line in self.entries:
            self.view.appendPlainText(line)
        bar = self.view.verticalScrollBar()
        bar.setValue(bar.maximum())

    # ---------------- actions ----------------
    def clear(self) -> None:
        self.entries.clear()
        self.view.clear()
        self.counter.setText("0")

    def export(self) -> None:
        default = str(Path.home() / "uka-kitchen-log.txt")
        path, _ = QFileDialog.getSaveFileName(
            self,
            self.state.t("log.export"),
            default,
            "Text (*.txt);;All files (*)",
        )
        if not path:
            return
        try:
            lines = list(self.state.logs)
            if not lines:
                lines = [text for _level, text in self.entries]
            header = f"UKA Kitchen - Log exportado em {datetime.now():%Y-%m-%d %H:%M:%S}"
            body = "\n".join(lines) if lines else "(nenhuma linha registrada)"
            Path(path).write_text(header + "\n" + body + "\n", encoding="utf-8")
            self.state.toast(self.state.t("log.exported"))
        except Exception as exc:  # noqa: BLE001 - surfaced in the UI
            self.state.toast(str(exc))

    def toggle(self) -> None:
        self.expanded = not self.expanded
        self._apply_expanded()

    def set_expanded(self, expanded: bool) -> None:
        self.expanded = bool(expanded)
        self._apply_expanded()

    def _apply_expanded(self) -> None:
        self.view.setVisible(self.expanded)
        self.toggle_button.setText("▼ Logs" if self.expanded else "▶ Logs")
        self.setFixedHeight(DRAWER_HEIGHT if self.expanded else HEADER_HEIGHT)

    def retranslate(self) -> None:
        self.clear_button.setText(self.state.t("log.clear"))
        self.export_button.setToolTip(self.state.t("log.export"))

    def dispose(self) -> None:
        try:
            self.state.log_added.disconnect(self._log_slot)
        except Exception:
            pass


# Backwards-compatible alias for the old panel name.
LogConsole = LogDrawer
