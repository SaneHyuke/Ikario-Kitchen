"""MIO-style left navigation sidebar for the Qt shell."""
from __future__ import annotations

from typing import Dict, List, Tuple

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QButtonGroup, QFrame, QLabel, QPushButton, QVBoxLayout, QWidget

from core.config import APP_NAME, VERSION

from . import theme


class Sidebar(QFrame):
    """Six-destination navigation rail with an M3 selected container."""

    changed = Signal(str)

    DESTINATIONS: List[Tuple[str, str, str]] = [
        ("start", "⌂", "nav.tab_start"),
        ("project", "▤", "nav.tab_project"),
        ("modify", "✎", "nav.tab_modify"),
        ("compile", "▶", "nav.tab_build"),
        ("scripts", "⌘", "nav.tab_scripts"),
        ("settings", "⚙", "nav.tab_settings"),
    ]

    def __init__(self, state, parent: QWidget | None = None):
        super().__init__(parent)
        self.state = state
        self.setObjectName("Sidebar")
        self._compact = False
        self._buttons: Dict[str, QPushButton] = {}
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(6, 10, 6, 10)
        layout.setSpacing(2)

        for key, glyph, label_key in self.DESTINATIONS:
            button = QPushButton(f"{glyph}   {state.t(label_key)}")
            button.setObjectName("NavItem")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.setProperty("glyph", glyph)
            button.setProperty("labelKey", label_key)
            button.clicked.connect(lambda _=False, k=key: self._on_click(k))
            self._group.addButton(button)
            self._buttons[key] = button
            layout.addWidget(button)

        layout.addStretch(1)
        self.version_label = QLabel(f"{APP_NAME}\nv{VERSION}")
        self.version_label.setObjectName("Muted")
        self.version_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.version_label.setStyleSheet(f"color: {theme.ON_SURFACE_VARIANT}; font-size: 10px;")
        layout.addWidget(self.version_label)

        self.setMinimumWidth(56)
        self.setMaximumWidth(190)
        self.select("start")

    # ---------------- events ----------------
    def _on_click(self, key: str) -> None:
        self.select(key)
        self.changed.emit(key)

    def select(self, key: str) -> None:
        button = self._buttons.get(key)
        if button is not None and not button.isChecked():
            button.setChecked(True)

    # ---------------- responsive ----------------
    def set_compact(self, compact: bool) -> None:
        if compact == self._compact:
            return
        self._compact = compact
        for key, button in self._buttons.items():
            glyph = button.property("glyph")
            if compact:
                button.setText(glyph)
                button.setToolTip(self.state.t(str(button.property("labelKey"))))
                button.setFixedWidth(44)
            else:
                button.setText(f"{glyph}   {self.state.t(str(button.property('labelKey')))}")
                button.setToolTip("")
                button.setFixedWidth(178)
        self.version_label.setVisible(not compact)
        self.setMaximumWidth(56 if compact else 190)

    def is_compact(self) -> bool:
        return self._compact

    def retranslate(self) -> None:
        for button in self._buttons.values():
            glyph = button.property("glyph")
            label = self.state.t(str(button.property("labelKey")))
            button.setText(glyph if self._compact else f"{glyph}   {label}")
            if self._compact:
                button.setToolTip(label)
