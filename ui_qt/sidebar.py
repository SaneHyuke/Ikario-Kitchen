"""Compact navigation rail (64px) for the Qt shell."""
from __future__ import annotations

from typing import Dict, List, Tuple

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QApplication, QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from . import theme

BASE_BUTTON_W = 168
BASE_BUTTON_H = 38
BASE_ICON_W = 22
BASE_RAIL_W = 188


class RailButton(QPushButton):
    """Full-width destination with a compact icon and readable label."""

    def __init__(self, glyph: str, label: str, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("RailItem")
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(BASE_BUTTON_W, BASE_BUTTON_H)

        column = QHBoxLayout(self)
        column.setContentsMargins(10, 0, 8, 0)
        column.setSpacing(10)
        self.icon_label = QLabel(glyph)
        self.icon_label.setObjectName("RailIcon")
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_label.setFixedWidth(BASE_ICON_W)
        self.text_label = QLabel(label)
        self.text_label.setObjectName("RailLabel")
        self.text_label.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.text_label.setWordWrap(False)
        from PySide6.QtWidgets import QSizePolicy

        self.text_label.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        for child in (self.icon_label, self.text_label):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            column.addWidget(child)
        self.toggled.connect(self._sync_active)

    def _sync_active(self, checked: bool) -> None:
        for child in (self.icon_label, self.text_label):
            child.setProperty("active", "true" if checked else "false")
            theme.repolish(child)

    def set_label(self, label: str) -> None:
        self.text_label.setText(label)
        self.setToolTip(label)

    def apply_scale(self, factor: float) -> None:
        """Reescala tamanho fixo do item conforme o zoom da interface."""
        self.setFixedSize(
            max(90, round(BASE_BUTTON_W * factor)),
            max(28, round(BASE_BUTTON_H * factor)),
        )
        self.icon_label.setFixedWidth(max(14, round(BASE_ICON_W * factor)))


class NavigationRail(QFrame):
    """Project workflow navigation with Settings anchored at the bottom."""

    changed = Signal(str)

    DESTINATIONS: List[Tuple[str, str, str, str]] = [
        ("home", "⌂", "nav.home", "Início"),
        ("extract", "⇩", "nav.extractor", "Extração"),
        ("partitions", "▦", "nav.partitions", "Partições"),
        ("boot", "◈", "nav.boot", "Boot"),
        ("debloater", "✂", "tweaks.debloater", "Debloater"),
        ("build", "▣", "nav.build", "Build/ZIP"),
    ]

    # Short labels keep the workflow list easy to scan.
    COMPACT_LABELS = {
        "boot": "Boot",
        "build": "Build/ZIP",
        "settings": "Settings",
    }

    def __init__(self, state, parent: QWidget | None = None):
        super().__init__(parent)
        self.state = state
        self.setObjectName("NavRail")
        self.setFixedWidth(BASE_RAIL_W)
        self._buttons: Dict[str, RailButton] = {}
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 12, 10, 12)
        layout.setSpacing(5)

        for key, glyph, label_key, fallback in self.DESTINATIONS:
            button = self._make_button(key, glyph, label_key, fallback)
            layout.addWidget(button, 0, Qt.AlignmentFlag.AlignHCenter)

        layout.addStretch(1)
        settings = self._make_button("settings", "⚙", "nav.settings", "Settings")
        layout.addWidget(settings, 0, Qt.AlignmentFlag.AlignHCenter)
        self.select("extract")

        scale_mgr = getattr(QApplication.instance(), "ui_scale", None)
        if scale_mgr is not None:
            scale_mgr.scale_changed.connect(lambda zoom, *_a: self.apply_scale(zoom / 100.0))
            self.apply_scale(scale_mgr.zoom_percent / 100.0)

    def apply_scale(self, factor: float) -> None:
        """Reescala largura do rail e de todos os itens com o zoom."""
        self.setFixedWidth(max(120, round(BASE_RAIL_W * factor)))
        for button in self._buttons.values():
            button.apply_scale(factor)

    def _make_button(self, key: str, glyph: str, label_key: str, fallback: str) -> RailButton:
        label = self.COMPACT_LABELS.get(key)
        if label is None:
            label = self.state.t(label_key)
            if label == label_key:
                label = fallback
        button = RailButton(glyph, label)
        button.setProperty("labelKey", label_key)
        button.setProperty("fallback", fallback)
        button.clicked.connect(lambda _=False, k=key: self._on_click(k))
        self._group.addButton(button)
        self._buttons[key] = button
        return button

    # ---------------- events ----------------
    def _on_click(self, key: str) -> None:
        self.select(key)
        self.changed.emit(key)

    def select(self, key: str) -> None:
        button = self._buttons.get(key)
        if button is not None and not button.isChecked():
            button.setChecked(True)

    # ---------------- compatibility ----------------
    def set_compact(self, _compact: bool) -> None:
        """The rail is always compact; kept for shell compatibility."""

    def is_compact(self) -> bool:
        return True

    def retranslate(self) -> None:
        for name, button in self._buttons.items():
            key = str(button.property("labelKey"))
            fallback = str(button.property("fallback"))
            label = self.COMPACT_LABELS.get(name)
            if label is None:
                label = self.state.t(key)
                if label == key:
                    label = fallback
            button.set_label(label)


# Backwards-compatible alias for code importing the old name.
Sidebar = NavigationRail
