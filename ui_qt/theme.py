"""Material 3 Expressive theme for the PySide6 desktop UI.

The palette mirrors the Material You dark scheme used by MIO Kitchen. Qt
paints most controls through the global stylesheet, so the module exposes a
single ``app_qss()`` template plus small helpers for buttons, cards and
badges that widgets can reuse.
"""
from __future__ import annotations

from string import Template
from typing import Optional

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

# ---------------------------------------------------------------------------
# Material 3 colour roles (dark)
# ---------------------------------------------------------------------------
PRIMARY = "#8F83FF"
ON_PRIMARY = "#003826"
PRIMARY_CONTAINER = "#302A63"
ON_PRIMARY_CONTAINER = "#E9E5FF"
SECONDARY = "#9AA3B8"
ON_SECONDARY = "#1D352C"
SECONDARY_CONTAINER = "#2A2C43"
ON_SECONDARY_CONTAINER = "#CDE8DA"
TERTIARY = "#52DFB0"
ON_TERTIARY = "#00344C"
TERTIARY_CONTAINER = "#163B30"
ON_TERTIARY_CONTAINER = "#C8E6FF"
ERROR = "#FFB4AB"
ON_ERROR = "#690005"
ERROR_CONTAINER = "#93000A"
ON_ERROR_CONTAINER = "#FFDAD6"
BACKGROUND = "#0E1017"
ON_BACKGROUND = "#E4E2F5"
SURFACE = "#0E1017"
ON_SURFACE = "#E4E2F5"
SURFACE_VARIANT = "#3F4945"
ON_SURFACE_VARIANT = "#9AA5B1"
SURFACE_CONTAINER_LOWEST = "#0A0F0C"
SURFACE_CONTAINER_LOW = "#171D19"
SURFACE_CONTAINER = "#1B211D"
SURFACE_CONTAINER_HIGH = "#262B27"
SURFACE_CONTAINER_HIGHEST = "#303632"
OUTLINE = "#89938D"
OUTLINE_VARIANT = "#3F4945"
INVERSE_SURFACE = "#DFE4DF"
INVERSE_ON_SURFACE = "#2C322E"
INVERSE_PRIMARY = "#006C4C"
SCRIM = "#000000"

# Semantic aliases used across the UI.
SUCCESS = "#52DFB0"
WARNING = "#FFD8A8"
MUTED = ON_SURFACE_VARIANT
TEXT = ON_SURFACE
ACCENT = PRIMARY
CONSOLE_BG = SURFACE_CONTAINER_LOWEST

# Shapes and typography.
RADIUS_CARD = 24
RADIUS_BUTTON = 18
RADIUS_INPUT = 12
RADIUS_CHIP = 16

FONT_FAMILIES = [
    "Google Sans",
    "Google Sans Flex",
    "Roboto",
    "Segoe UI",
    "Noto Sans",
    "DejaVu Sans",
]
MONO_FAMILIES = [
    "Cascadia Code",
    "JetBrains Mono",
    "Consolas",
    "Roboto Mono",
    "DejaVu Sans Mono",
]

_TOKEN_NAMES = (
    "primary on_primary primary_container on_primary_container "
    "secondary on_secondary secondary_container on_secondary_container "
    "tertiary on_tertiary tertiary_container on_tertiary_container "
    "error on_error error_container on_error_container "
    "background on_background surface on_surface surface_variant "
    "on_surface_variant surface_container_lowest surface_container_low "
    "surface_container surface_container_high surface_container_highest "
    "outline outline_variant inverse_surface inverse_on_surface "
    "inverse_primary scrim"
).split()


def palette_tokens() -> dict[str, str]:
    """Return the colour roles keyed by their M3 token name."""
    import sys

    module = sys.modules[__name__]
    return {name: getattr(module, name.upper()) for name in _TOKEN_NAMES}


# ---------------------------------------------------------------------------
# Global stylesheet
# ---------------------------------------------------------------------------
_QSS = Template(
    """
QMainWindow, QDialog { background-color: $surface; }
QWidget { color: $on_surface; }
QStackedWidget { background: transparent; }
QScrollArea { background: transparent; border: none; }
QScrollArea > QWidget > QWidget { background: transparent; }
QSplitter::handle { background: $outline_variant; }
QSplitter::handle:horizontal { width: 1px; }
QSplitter::handle:vertical { height: 1px; }

/* ---------------- Shell chrome ---------------- */
QFrame#HeaderBar {
    background-color: $surface_container;
    border-bottom: 1px solid $outline_variant;
}
QFrame#Sidebar {
    background-color: $surface_container_low;
    border-right: 1px solid $outline_variant;
}
QFrame#InspectorPanel {
    background-color: $surface_container_low;
    border-left: 1px solid $outline_variant;
}
QFrame#LogConsole {
    background-color: $surface_container_low;
    border-top: 1px solid $outline_variant;
}
QFrame#StatusFooter {
    background-color: $surface_container;
    border-top: 1px solid $outline_variant;
}
QStatusBar {
    background-color: $surface_container;
    color: $on_surface_variant;
    border-top: 1px solid $outline_variant;
}
QStatusBar::item { border: none; }

/* ---------------- Surfaces ---------------- */
QFrame#Card, QFrame#MetricCard, QFrame#TonalSurface {
    background-color: $surface_container_high;
    border: 1px solid $outline_variant;
    border-radius: 24px;
}
QFrame#MetricCard { background-color: $surface_container; }
QFrame#TonalSurface { background-color: $surface_container_low; border-radius: 20px; }
QFrame#ConsoleSurface {
    background-color: $surface_container_lowest;
    border: 1px solid $outline_variant;
    border-radius: 16px;
}
QLabel { background: transparent; }
QLabel#Muted { color: $on_surface_variant; }
QLabel#PageTitle { font-size: 24px; font-weight: 700; color: $on_surface; }
QLabel#PageSubtitle { font-size: 12px; color: $on_surface_variant; }
QLabel#SectionTitle { font-size: 15px; font-weight: 600; color: $on_surface; }
QLabel#MetricValue { font-size: 24px; font-weight: 700; color: $on_surface; }
QLabel#MetricTitle { font-size: 11px; font-weight: 600; color: $on_surface_variant; }
QLabel#Badge { border-radius: 16px; padding: 3px 10px; font-size: 11px; font-weight: 700; }
QLabel#LogBadge {
    background-color: $error;
    color: $on_error;
    border-radius: 9px;
    padding: 1px 6px;
    font-size: 10px;
    font-weight: 700;
}
QLabel#FieldLabel { font-size: 11px; color: $on_surface_variant; font-weight: 600; }
QLabel#Hint { font-size: 11px; color: $on_surface_variant; }

/* ---------------- Buttons ---------------- */
QPushButton, QToolButton {
    background-color: $surface_container_high;
    color: $on_surface;
    border: 1px solid $outline_variant;
    border-radius: 18px;
    padding: 8px 18px;
    font-size: 13px;
    font-weight: 500;
}
QPushButton:hover, QToolButton:hover { background-color: $surface_container_highest; }
QPushButton:pressed, QToolButton:pressed {
    background-color: $secondary_container;
    color: $on_secondary_container;
}
QPushButton:disabled, QToolButton:disabled {
    background-color: $surface_container_low;
    color: $on_surface_variant;
    border-color: transparent;
}
QPushButton[variant="filled"] {
    background-color: $primary;
    color: $on_primary;
    border: 1px solid $primary;
    font-weight: 600;
}
QPushButton[variant="filled"]:hover { background-color: $inverse_primary; border-color: $inverse_primary; }
QPushButton[variant="filled"]:pressed {
    background-color: $primary_container;
    color: $on_primary_container;
    border-color: $primary_container;
}
QPushButton[variant="tonal"] {
    background-color: $primary_container;
    color: $on_primary_container;
    border: 1px solid $primary_container;
    font-weight: 600;
}
QPushButton[variant="tonal"]:hover { background-color: $secondary_container; color: $on_secondary_container; }
QPushButton[variant="outlined"] {
    background-color: transparent;
    color: $primary;
    border: 1px solid $outline_variant;
}
QPushButton[variant="outlined"]:hover {
    background-color: $surface_container_high;
    border-color: $primary;
}
QPushButton[variant="text"] {
    background-color: transparent;
    color: $primary;
    border: 1px solid transparent;
    padding: 6px 10px;
}
QPushButton[variant="text"]:hover { background-color: $surface_container_high; }
QPushButton[variant="error"] {
    background-color: transparent;
    color: $error;
    border: 1px solid $error_container;
    font-weight: 600;
}
QPushButton[variant="error"]:hover { background-color: $error_container; color: $on_error_container; }
QToolButton { padding: 7px 10px; }

/* Sidebar navigation */
QPushButton#NavItem {
    background-color: transparent;
    color: $on_surface_variant;
    border: 1px solid transparent;
    border-radius: 16px;
    padding: 11px 14px;
    text-align: left;
    font-size: 14px;
    font-weight: 500;
}
QPushButton#NavItem:hover { background-color: $surface_container_high; color: $on_surface; }
QPushButton#NavItem:checked {
    background-color: $primary_container;
    color: $primary;
    border: 1px solid $primary;
    font-weight: 700;
}

/* ---------------- Inputs ---------------- */
QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit, QTimeEdit {
    background-color: $surface_container_highest;
    color: $on_surface;
    border: 1px solid $outline_variant;
    border-radius: 12px;
    padding: 7px 12px;
    min-height: 20px;
    selection-background-color: $primary;
    selection-color: $on_primary;
}
QLineEdit:hover, QComboBox:hover, QSpinBox:hover, QDoubleSpinBox:hover {
    background-color: $surface_container_high;
}
QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {
    border: 1px solid $primary;
    background-color: $surface_container_highest;
}
QLineEdit:disabled, QComboBox:disabled { color: $on_surface_variant; background-color: $surface_container_low; }
QComboBox::drop-down { border: none; width: 26px; }
QComboBox QAbstractItemView {
    background-color: $surface_container;
    color: $on_surface;
    border: 1px solid $outline_variant;
    border-radius: 12px;
    padding: 4px;
    selection-background-color: $secondary_container;
    selection-color: $on_secondary_container;
}
QPlainTextEdit, QTextEdit, QTextBrowser {
    background-color: $surface_container_highest;
    color: $on_surface;
    border: 1px solid $outline_variant;
    border-radius: 12px;
    padding: 8px 10px;
    selection-background-color: $primary;
    selection-color: $on_primary;
}
QPlainTextEdit:focus, QTextEdit:focus { border: 1px solid $primary; }
QTextEdit#LogView {
    background-color: $surface_container_lowest;
    border: 1px solid $outline_variant;
    border-radius: 14px;
    font-size: 12px;
}

/* ---------------- Tabs ---------------- */
QTabWidget::pane {
    border: 1px solid $outline_variant;
    border-radius: 20px;
    background-color: $surface_container_low;
    top: -1px;
}
QTabWidget::tab-bar { left: 10px; }
QTabBar::tab {
    background: transparent;
    color: $on_surface_variant;
    padding: 8px 16px;
    margin: 4px 3px;
    border-radius: 14px;
    font-weight: 500;
}
QTabBar::tab:hover { background-color: $surface_container_high; color: $on_surface; }
QTabBar::tab:selected {
    background-color: $primary_container;
    color: $on_primary_container;
    font-weight: 700;
}

/* ---------------- Item views ---------------- */
QTableWidget, QTableView, QTreeView, QListWidget, QListView {
    background-color: $surface_container_low;
    alternate-background-color: $surface_container;
    color: $on_surface;
    border: 1px solid $outline_variant;
    border-radius: 16px;
    gridline-color: $outline_variant;
    selection-background-color: $secondary_container;
    selection-color: $on_secondary_container;
    outline: none;
}
QTableWidget::item, QTreeView::item, QListWidget::item {
    padding: 6px;
    border-radius: 8px;
}
QTableWidget::item:hover, QTreeView::item:hover, QListWidget::item:hover {
    background-color: $surface_container_high;
}
QListWidget::item:selected, QTreeView::item:selected, QTableWidget::item:selected {
    background-color: $secondary_container;
    color: $on_secondary_container;
}
QHeaderView::section {
    background-color: $surface_container;
    color: $primary;
    border: none;
    border-bottom: 1px solid $outline_variant;
    padding: 8px;
    font-weight: 600;
    font-size: 12px;
}
QTableCornerButton::section { background-color: $surface_container; border: none; }

/* ---------------- Misc controls ---------------- */
QCheckBox { spacing: 8px; color: $on_surface; }
QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 6px;
    border: 2px solid $outline;
    background: transparent;
}
QCheckBox::indicator:hover { border-color: $primary; }
QCheckBox::indicator:checked { background-color: $primary; border-color: $primary; }
QRadioButton { spacing: 8px; }
QProgressBar {
    background-color: $surface_container_highest;
    border: none;
    border-radius: 8px;
    min-height: 18px;
    max-height: 18px;
    text-align: center;
    color: transparent;
}
QProgressBar::chunk { background-color: $primary; border-radius: 6px; }
QSlider::groove:horizontal { height: 6px; background: $surface_container_highest; border-radius: 3px; }
QSlider::sub-page:horizontal { background: $primary; border-radius: 3px; }
QSlider::handle:horizontal {
    background: $primary;
    width: 18px;
    margin: -7px 0;
    border-radius: 9px;
}
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: $outline_variant; border-radius: 5px; min-height: 24px; }
QScrollBar::handle:vertical:hover { background: $outline; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: none; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: $outline_variant; border-radius: 5px; min-width: 24px; }
QScrollBar::handle:horizontal:hover { background: $outline; }
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal { width: 0; }
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal { background: none; }
QMenu {
    background-color: $surface_container;
    color: $on_surface;
    border: 1px solid $outline_variant;
    border-radius: 12px;
    padding: 6px;
}
QMenu::item { padding: 7px 18px; border-radius: 8px; }
QMenu::item:selected { background-color: $secondary_container; color: $on_secondary_container; }
QMenu::separator { height: 1px; background: $outline_variant; margin: 5px 8px; }
QToolTip {
    background-color: $inverse_surface;
    color: $inverse_on_surface;
    border: none;
    border-radius: 8px;
    padding: 5px 8px;
}
QGroupBox {
    border: 1px solid $outline_variant;
    border-radius: 16px;
    margin-top: 14px;
    padding: 12px;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin;
    left: 14px;
    padding: 0 6px;
    color: $primary;
}
"""
)


def app_qss() -> str:
    """Render the global stylesheet with the Material colour tokens."""
    return _QSS.safe_substitute(palette_tokens())


# ---------------------------------------------------------------------------
# Typography
# ---------------------------------------------------------------------------
def font(size: float = 13, weight: Optional[QFont.Weight] = None, mono: bool = False) -> QFont:
    """Create an application font with graceful family fallbacks."""
    value = QFont()
    value.setFamilies(MONO_FAMILIES if mono else FONT_FAMILIES)
    value.setPointSizeF(float(size))
    if weight is not None:
        value.setWeight(weight)
    return value


# ---------------------------------------------------------------------------
# Widget helpers
# ---------------------------------------------------------------------------
def repolish(widget: QWidget) -> None:
    """Re-apply the stylesheet after changing a dynamic property."""
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


def button_variant(button: QPushButton, variant: str = "filled") -> QPushButton:
    """Set the M3 variant (filled/tonal/outlined/text/error) of a button."""
    button.setProperty("variant", variant)
    repolish(button)
    return button


def make_button(text: str, variant: str = "filled", glyph: str = "", parent: Optional[QWidget] = None) -> QPushButton:
    """Create a themed push button."""
    button = QPushButton(f"{glyph}  {text}".strip() if glyph else text, parent)
    button.setCursor(Qt.CursorShape.PointingHandCursor)
    return button_variant(button, variant)


def card_role(widget: QWidget, role: str = "Card") -> QWidget:
    """Assign one of the surface roles (Card/MetricCard/TonalSurface)."""
    widget.setObjectName(role)
    repolish(widget)
    return widget


def tonal_colors(color: str) -> tuple[str, str]:
    """Return (container, content) colours for a tonal accent."""
    mapping = {
        PRIMARY: (PRIMARY_CONTAINER, ON_PRIMARY_CONTAINER),
        SUCCESS: (PRIMARY_CONTAINER, ON_PRIMARY_CONTAINER),
        TERTIARY: (TERTIARY_CONTAINER, ON_TERTIARY_CONTAINER),
        WARNING: ("#493618", "#FFE2BC"),
        ERROR: (ERROR_CONTAINER, ON_ERROR_CONTAINER),
        SECONDARY: (SECONDARY_CONTAINER, ON_SECONDARY_CONTAINER),
        MUTED: (SURFACE_CONTAINER, ON_SURFACE_VARIANT),
    }
    return mapping.get(color, (SURFACE_CONTAINER_HIGH, ON_SURFACE))


def badge_style(label: QWidget, color: str = PRIMARY) -> QWidget:
    """Paint a small tonal pill on a label."""
    container, content = tonal_colors(color)
    label.setStyleSheet(
        "QLabel {"
        f"background-color: {container}; color: {content};"
        "border: 1px solid rgba(255,255,255,0.06);"
        "border-radius: 16px; padding: 3px 10px; font-size: 11px; font-weight: 700;"
        "}"
    )
    return label


# ---------------------------------------------------------------------------
# Application theme
# ---------------------------------------------------------------------------
def _apply_palette(app: QApplication, tokens: dict[str, str]) -> None:
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(tokens["surface"]))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(tokens["on_surface"]))
    palette.setColor(QPalette.ColorRole.Base, QColor(tokens["surface_container_lowest"]))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(tokens["surface_container"]))
    palette.setColor(QPalette.ColorRole.Text, QColor(tokens["on_surface"]))
    palette.setColor(QPalette.ColorRole.Button, QColor(tokens["surface_container_high"]))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(tokens["on_surface"]))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(tokens["primary"]))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor(tokens["on_primary"]))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(tokens["inverse_surface"]))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor(tokens["inverse_on_surface"]))
    palette.setColor(QPalette.ColorRole.PlaceholderText, QColor(tokens["on_surface_variant"]))
    palette.setColor(QPalette.ColorRole.Link, QColor(tokens["primary"]))
    palette.setColor(QPalette.ColorRole.BrightText, QColor(tokens["error"]))
    app.setPalette(palette)


def apply_theme(app: QApplication) -> None:
    """Apply fonts, palette and the global dark stylesheet. Idempotent."""
    try:
        app.setStyle("Fusion")
    except Exception:
        pass
    app.setFont(font(10))
    tokens = palette_tokens()
    _apply_palette(app, tokens)
    app.setStyleSheet(app_qss())
