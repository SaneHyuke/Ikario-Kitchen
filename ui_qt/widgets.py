"""Reusable Material 3 widgets for the Qt UI."""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Callable, Iterable, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from . import theme


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def human_size(num: float, precision: int = 1) -> str:
    value = float(num or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.{precision}f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return f"{value:.{precision}f} TB"


def muted(text: str = "", parent: Optional[QWidget] = None) -> QLabel:
    label = QLabel(text, parent)
    label.setObjectName("Muted")
    label.setWordWrap(True)
    return label


def hint(text: str, parent: Optional[QWidget] = None) -> QLabel:
    label = QLabel(text, parent)
    label.setObjectName("Hint")
    label.setWordWrap(True)
    return label


def field_label(text: str, parent: Optional[QWidget] = None) -> QLabel:
    label = QLabel(text, parent)
    label.setObjectName("FieldLabel")
    label.setWordWrap(True)
    label.setToolTip(text)
    return label


def hline(parent: Optional[QWidget] = None) -> QFrame:
    line = QFrame(parent)
    line.setFrameShape(QFrame.Shape.HLine)
    line.setStyleSheet(f"color: {theme.OUTLINE_VARIANT}; background: {theme.OUTLINE_VARIANT}; max-height: 1px; border: none;")
    return line


def selectable(label: QLabel) -> QLabel:
    label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    return label


def wrap_scroll(content: QWidget) -> QScrollArea:
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.Shape.NoFrame)
    area.setWidget(content)
    return area


def path_row(line: QLineEdit, on_browse: Callable[[], None], button_text: str = "…") -> QWidget:
    """Line edit + browse button on a single row."""
    row = QWidget()
    layout = QHBoxLayout(row)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    layout.addWidget(line, 1)
    button = theme.make_button(button_text, "tonal")
    button.setFixedWidth(44)
    button.clicked.connect(lambda _=False: on_browse())
    layout.addWidget(button)
    return row


def combo(items: Iterable[str], current: Optional[str] = None) -> QComboBox:
    box = QComboBox()
    for item in items:
        box.addItem(str(item))
    if current is not None:
        index = box.findText(str(current))
        if index >= 0:
            box.setCurrentIndex(index)
    return box


def read_only_text(height: int = 160, mono: bool = True) -> QPlainTextEdit:
    edit = QPlainTextEdit()
    edit.setReadOnly(True)
    edit.setMaximumHeight(height)
    edit.setMinimumHeight(min(height, 80))
    if mono:
        edit.setFont(theme.font(9, mono=True))
    return edit


def data_table(headers: Iterable[str], stretch_last: bool = True, row_height: int = 32) -> QTableWidget:
    # Altura da linha acompanha o zoom/fonte base atuais (10pt = 100%).
    try:
        from PySide6.QtWidgets import QApplication

        _app = QApplication.instance()
        _pt = _app.font().pointSize() if _app is not None else 10
        row_height = max(24, round(row_height * (_pt / 10.0))) if _pt else row_height
    except Exception:
        pass
    table = QTableWidget(0, len(list(headers)))
    table.setHorizontalHeaderLabels(list(headers))
    table.verticalHeader().setVisible(False)
    table.verticalHeader().setDefaultSectionSize(row_height)
    table.verticalHeader().setMinimumSectionSize(min(24, row_height))
    table.setAlternatingRowColors(True)
    table.setShowGrid(False)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setWordWrap(False)
    header = table.horizontalHeader()
    header.setHighlightSections(False)
    header.setFixedHeight(28)
    header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    if stretch_last:
        header.setStretchLastSection(True)
    table.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
    return table


def table_item(value: object, color: Optional[str] = None) -> QTableWidgetItem:
    item = QTableWidgetItem("" if value is None else str(value))
    if color:
        from PySide6.QtGui import QColor

        item.setForeground(QColor(color))
    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
    return item


def _tint(color: str, alpha: float) -> str:
    from PySide6.QtGui import QColor

    value = QColor(color)
    return f"rgba({value.red()}, {value.green()}, {value.blue()}, {alpha:.2f})"


class FsBadge(QLabel):
    """Tiny coloured filesystem pill (EROFS/EXT4/F2FS/IMG)."""

    def __init__(self, fs: str = "", parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.setFixedHeight(18)
        self.set_fs(fs)

    def set_fs(self, fs: str) -> None:
        key = (fs or "?").upper().strip()
        if key not in theme.FS_COLORS:
            if key.startswith("EROFS"):
                key = "EROFS"
            elif key.startswith("EXT"):
                key = "EXT4"
            elif key.startswith("F2FS"):
                key = "F2FS"
            elif key in ("RAW", "BIN", "BOOT"):
                key = "IMG"
            else:
                key = "UNKNOWN"
        color = theme.FS_COLORS.get(key, theme.MUTED)
        self.setText(key)
        self.setToolTip(key)
        self.setStyleSheet(
            "QLabel {"
            f"background-color: {_tint(color, 0.16)}; color: {color};"
            "border-radius: 4px; padding: 1px 6px; font-size: 10px; font-weight: 700;"
            "}"
        )


def quick_action(text: str, callback: Callable[[], None], variant: str = "") -> QPushButton:
    """Compact 24px-high action button used inside dense table rows."""
    button = QPushButton(text)
    button.setObjectName("QuickAction")
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    button.setFixedHeight(24)
    if variant:
        button.setProperty("variant", variant)
    button.clicked.connect(lambda _=False: callback())
    return button


def action_row(actions: Iterable[tuple[str, Callable[[], None], str]]) -> QWidget:
    """Horizontal holder for compact row actions."""
    holder = QWidget()
    layout = QHBoxLayout(holder)
    layout.setContentsMargins(4, 1, 4, 1)
    layout.setSpacing(3)
    for text, callback, variant in actions:
        layout.addWidget(quick_action(text, callback, variant))
    layout.addStretch(1)
    return holder


# ---------------------------------------------------------------------------
# Core widgets
# ---------------------------------------------------------------------------
class TonalIcon(QLabel):
    """Rounded tonal square holding a glyph or short icon text."""

    def __init__(self, glyph: str, color: str = theme.PRIMARY, size: int = 40, parent: Optional[QWidget] = None):
        super().__init__(glyph, parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setFixedSize(size, size)
        container, _content = theme.tonal_colors(color)
        self.setStyleSheet(
            "QLabel {"
            f"background-color: {container}; color: {color};"
            f"border-radius: {max(10, size // 3)}px;"
            f"font-size: {max(12, int(size * 0.45))}px; font-weight: 700;"
            "}"
        )


class StatusBadge(QLabel):
    """Small tonal pill used for OK / warning / error states."""

    def __init__(self, text: str = "", color: str = theme.MUTED, parent: Optional[QWidget] = None):
        super().__init__(text, parent)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.set_status(text, color)

    def set_status(self, text: str, color: str = theme.MUTED) -> None:
        self.setText(text)
        theme.badge_style(self, color)


class SectionHeader(QWidget):
    """Expressive section title with optional tonal icon and subtitle."""

    def __init__(
        self,
        title: str,
        subtitle: Optional[str] = None,
        glyph: Optional[str] = None,
        color: str = theme.PRIMARY,
        big: bool = False,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        if glyph:
            layout.addWidget(TonalIcon(glyph, color, 30 if big else 24), 0, Qt.AlignmentFlag.AlignVCenter)
        column = QVBoxLayout()
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(1)
        title_label = QLabel(title)
        title_label.setObjectName("PageTitle" if big else "SectionTitle")
        title_label.setWordWrap(True)
        column.addWidget(title_label)
        if subtitle:
            sub = QLabel(subtitle)
            sub.setObjectName("PageSubtitle" if big else "Muted")
            sub.setWordWrap(True)
            column.addWidget(sub)
        layout.addLayout(column, 1)


class Card(QFrame):
    """Tonal card container with a vertical body layout."""

    def __init__(self, parent: Optional[QWidget] = None, padding: int = 8, role: str = "Card"):
        super().__init__(parent)
        self.setObjectName(role)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(padding, padding, padding, padding)
        self.body.setSpacing(5)

    def add(self, widget: QWidget, stretch: int = 0) -> QWidget:
        self.body.addWidget(widget, stretch)
        return widget

    def add_layout(self, layout):
        self.body.addLayout(layout)
        return layout


class MetricCard(Card):
    """Compact statistic card: tonal icon, value and caption."""

    def __init__(
        self,
        title: str,
        value: str = "—",
        glyph: str = "◆",
        color: str = theme.PRIMARY,
        hint_text: str = "",
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent, padding=10, role="MetricCard")
        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(TonalIcon(glyph, color, 26))
        title_label = QLabel(title.upper())
        title_label.setObjectName("MetricTitle")
        title_label.setWordWrap(True)
        top.addWidget(title_label, 1)
        self.add_layout(top)
        self.value_label = QLabel(value)
        self.value_label.setObjectName("MetricValue")
        self.add(self.value_label)
        self.hint_label = hint(hint_text)
        self.hint_label.setWordWrap(False)
        self.add(self.hint_label)

    def set_value(self, value: str, hint_text: Optional[str] = None) -> None:
        self.value_label.setText(value)
        if hint_text is not None:
            self.hint_label.setText(hint_text)
            self.hint_label.setToolTip(hint_text)


class PartitionRow(Card):
    """Row for a detected partition with extract/edit/clear actions."""

    def __init__(
        self,
        name: str,
        fs: str,
        size: str,
        extracted: bool = False,
        on_extract: Optional[Callable[[], None]] = None,
        on_edit: Optional[Callable[[], None]] = None,
        on_clear: Optional[Callable[[], None]] = None,
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent, padding=6)
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(TonalIcon("✓" if extracted else "◇", theme.SUCCESS if extracted else theme.MUTED, 24))
        column = QVBoxLayout()
        column.setSpacing(1)
        title = QLabel(name)
        title.setStyleSheet("font-weight: 700; font-size: 13px;")
        column.addWidget(title)
        subtitle = muted(f"{fs} • {size}")
        column.addWidget(subtitle)
        row.addLayout(column, 1)
        row.addWidget(StatusBadge("Extraída" if extracted else "Detectada", theme.SUCCESS if extracted else theme.PRIMARY))

        for glyph, tooltip, callback, variant in (
            ("⇩", "Extrair", on_extract, "tonal"),
            ("✎", "Editar", on_edit, "outlined"),
            ("⌫", "Limpar", on_clear, "error"),
        ):
            if callback is None:
                continue
            button = QToolButton()
            button.setText(glyph)
            button.setToolTip(tooltip)
            button.setProperty("variant", variant)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _=False, cb=callback: cb())
            row.addWidget(button)
        self.add_layout(row)


class KeyValueRow(QWidget):
    """Muted caption + selectable value."""

    def __init__(self, key: str, value: str = "—", parent: Optional[QWidget] = None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        key_label = QLabel(key)
        key_label.setObjectName("Muted")
        key_label.setMinimumWidth(96)
        key_label.setWordWrap(True)
        key_label.setToolTip(key)
        self.value_label = selectable(QLabel(value))
        self.value_label.setWordWrap(True)
        layout.addWidget(key_label)
        layout.addWidget(self.value_label, 1)

    def set_value(self, value: str) -> None:
        self.value_label.setText(value)


class InspectorPanel(QFrame):
    """Right-hand project inspector (hidden on narrow windows)."""

    navigate = Signal(str)

    def __init__(self, state, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.state = state
        self.setObjectName("InspectorPanel")
        self.setMinimumWidth(220)
        self.setMaximumWidth(280)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(5)

        layout.addWidget(SectionHeader(state.t("project_inspector.title"), glyph="◈"))
        self.name_row = KeyValueRow(state.t("project_inspector.name"))
        self.path_row = KeyValueRow(state.t("common.path"))
        self.input_row = KeyValueRow(state.t("extractor.source"))
        self.partitions_row = KeyValueRow(state.t("dashboard.summary.partitions"))
        self.binaries_row = KeyValueRow(state.t("header.binaries"))
        self.free_row = KeyValueRow(state.t("dashboard.free_space"))
        for row in (self.name_row, self.path_row, self.input_row, self.partitions_row, self.binaries_row, self.free_row):
            layout.addWidget(row)
        layout.addWidget(hline())
        layout.addWidget(SectionHeading(state.t("dashboard.quick_actions")))
        for label, key in (
            (state.t("nav.extractor"), "project"),
            (state.t("nav.build"), "compile"),
            (state.t("crb.script_manager"), "scripts"),
        ):
            button = theme.make_button(label, "outlined")
            button.clicked.connect(lambda _=False, k=key: self.navigate.emit(k))
            layout.addWidget(button)
        layout.addStretch(1)
        self.refresh()

    def refresh(self) -> None:
        project = self.state.current_project
        if project is None:
            self.name_row.set_value(self.state.t("dashboard.no_projects_short"))
            self.path_row.set_value("—")
            self.input_row.set_value("—")
        else:
            self.name_row.set_value(project.name)
            self.path_row.set_value(project.path)
            source = project.source_file or ""
            if not source and project.input_dir.exists():
                files = sorted(project.input_dir.iterdir())
                source = str(files[0]) if files else ""
            self.input_row.set_value(Path(source).name if source else "—")
        try:
            images = self.state.extractor.list_images(project.work_dir) if project else []
        except Exception:
            images = []
        self.partitions_row.set_value(str(len(images)))
        ok, total = self.state.binary_counts()
        self.binaries_row.set_value(f"{ok}/{total}")
        try:
            usage = shutil.disk_usage(str(project.dir) if project else str(Path.home()))
            self.free_row.set_value(human_size(usage.free))
        except Exception:
            self.free_row.set_value("—")


class SectionHeading(QLabel):
    def __init__(self, text: str, parent: Optional[QWidget] = None):
        super().__init__(text, parent)
        self.setObjectName("SectionTitle")
