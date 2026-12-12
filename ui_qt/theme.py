"""Material 3 Expressive theme for the PySide6 desktop UI.

The palette is a compact, high-contrast dark scheme with a mint accent
(#52DFB0). Qt paints most controls through the global stylesheet loaded from
``theme.qss``; this module exposes ``app_qss()`` plus small helpers for
buttons, cards and badges that widgets can reuse.
"""
from __future__ import annotations

from pathlib import Path
from string import Template
from typing import Optional

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QPushButton, QWidget

# ---------------------------------------------------------------------------
# Material 3 colour roles (Expressive Dark, mint accent)
# ---------------------------------------------------------------------------
PRIMARY = "#52DFB0"
ON_PRIMARY = "#003826"
PRIMARY_CONTAINER = "#163B30"
ON_PRIMARY_CONTAINER = "#B6F2DD"
SECONDARY = "#9AA3B8"
ON_SECONDARY = "#1D352C"
SECONDARY_CONTAINER = "#24313A"
ON_SECONDARY_CONTAINER = "#D3E8E0"
TERTIARY = "#52DFB0"
ON_TERTIARY = "#00344C"
TERTIARY_CONTAINER = "#163B30"
ON_TERTIARY_CONTAINER = "#B6F2DD"
ERROR = "#FFB4AB"
ON_ERROR = "#690005"
ERROR_CONTAINER = "#93000A"
ON_ERROR_CONTAINER = "#FFDAD6"
BACKGROUND = "#121517"
ON_BACKGROUND = "#E3E6E5"
SURFACE = "#121517"
ON_SURFACE = "#E3E6E5"
SURFACE_VARIANT = "#202529"
ON_SURFACE_VARIANT = "#9AA5B1"
SURFACE_CONTAINER_LOWEST = "#0D1012"
SURFACE_CONTAINER_LOW = "#181C1F"
SURFACE_CONTAINER = "#181C1F"
SURFACE_CONTAINER_HIGH = "#202529"
SURFACE_CONTAINER_HIGHEST = "#262C31"
OUTLINE = "#4A555C"
OUTLINE_VARIANT = "#2A3035"
INVERSE_SURFACE = "#E3E6E5"
INVERSE_ON_SURFACE = "#2C322E"
INVERSE_PRIMARY = "#7FEBC7"
SCRIM = "#000000"

# Semantic aliases used across the UI.
SUCCESS = "#52DFB0"
WARNING = "#FFC46B"
MUTED = ON_SURFACE_VARIANT
TEXT = ON_SURFACE
ACCENT = PRIMARY
CONSOLE_BG = "#0D1012"

# Filesystem badge colours used by the partition table.
FS_COLORS = {
    "EROFS": "#52DFB0",
    "EXT4": "#7FB4FF",
    "F2FS": "#C7A0FF",
    "IMG": "#FFC46B",
    "SQUASHFS": "#FF9E80",
    "UNKNOWN": "#9AA5B1",
    "?": "#9AA5B1",
}

# Shapes and typography.
RADIUS_CARD = 6
RADIUS_BUTTON = 5
RADIUS_INPUT = 5
RADIUS_CHIP = 10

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
    "inverse_primary scrim console_bg"
).split()


def palette_tokens() -> dict[str, str]:
    """Return the colour roles keyed by their M3 token name."""
    import sys

    module = sys.modules[__name__]
    return {name: getattr(module, name.upper()) for name in _TOKEN_NAMES}


# ---------------------------------------------------------------------------
# Global stylesheet
# ---------------------------------------------------------------------------
_QSS_PATH = Path(__file__).with_name("theme.qss")
_FALLBACK_QSS = "QWidget { color: $on_surface; background: $surface; }"


def _load_qss_template() -> Template:
    """Load the global stylesheet shipped next to this module."""
    try:
        return Template(_QSS_PATH.read_text(encoding="utf-8"))
    except OSError:
        return Template(_FALLBACK_QSS)


_QSS = _load_qss_template()


def app_qss() -> str:
    """Render the global stylesheet with the Material colour tokens."""
    return _QSS.safe_substitute(palette_tokens())


# ---------------------------------------------------------------------------
# Cyberpunk Neon HUD theme (alternative skin, same selectors as theme.qss)
# ---------------------------------------------------------------------------
_CYBER_QSS_PATH = Path(__file__).with_name("theme_cyber_hud.qss")

CYBER_TOKENS: dict[str, str] = {
    "surface": "#070B11",
    "on_surface": "#DCE8F5",
    "surface_container_lowest": "#05080D",
    "surface_container": "#0B131E",
    "surface_container_high": "#0E1A28",
    "primary": "#00F0FF",
    "on_primary": "#04131A",
    "inverse_surface": "#0B131E",
    "inverse_on_surface": "#DCE8F5",
    "on_surface_variant": "#6B88A6",
    "error": "#F87171",
}


def cyber_qss() -> str:
    """Load the literal Cyberpunk Neon HUD stylesheet."""
    try:
        return _CYBER_QSS_PATH.read_text(encoding="utf-8")
    except OSError:
        return app_qss()


def _ui_settings():
    from PySide6.QtCore import QSettings

    return QSettings("UKA", "UKA Kitchen")


def is_cyber_enabled() -> bool:
    """Whether the user picked the Cyber HUD skin (persisted in QSettings)."""
    try:
        return bool(_ui_settings().value("ui/cyber_hud", False, type=bool))
    except Exception:
        return False


def set_cyber_enabled(app: QApplication, enabled: bool) -> None:
    """Persist the skin choice and re-apply it live."""
    try:
        _ui_settings().setValue("ui/cyber_hud", bool(enabled))
    except Exception:
        pass
    apply_theme(app, cyber=enabled)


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
        WARNING: ("#3A2C12", WARNING),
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
        "border-radius: 10px; padding: 2px 8px; font-size: 10px; font-weight: 700;"
        "}"
    )
    return label


def pill_style(label: QWidget, color: str = PRIMARY) -> QWidget:
    """Paint a compact status pill (10px radius) with a translucent tint."""
    container, content = tonal_colors(color)
    label.setStyleSheet(
        "QLabel {"
        f"background-color: {container}; color: {content};"
        "border: 1px solid rgba(255,255,255,0.05);"
        "border-radius: 10px; padding: 2px 9px; font-size: 10px; font-weight: 700;"
        "}"
    )
    return label


# ---------------------------------------------------------------------------
# Application theme
# ---------------------------------------------------------------------------
_SCALE_MANAGER = None  # UiScaleManager registrado pelo app (ui_qt/ui_scale.py)


def register_scale_manager(manager) -> None:
    """Registra o gerenciador de zoom/fonte; o QSS final passa por ele."""
    global _SCALE_MANAGER
    _SCALE_MANAGER = manager


def scale_manager():
    """Retorna o UiScaleManager registrado (ou None fora do app completo)."""
    return _SCALE_MANAGER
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


def apply_theme(app: QApplication, cyber: bool = False) -> None:
    """Apply fonts, palette and stylesheet. Idempotent.

    ``cyber=True`` troca a pele para o Cyberpunk Neon HUD
    (``theme_cyber_hud.qss``) mantendo os mesmos seletores da UI.
    """
    try:
        app.setStyle("Fusion")
    except Exception:
        pass
    app.setFont(font(10))
    if cyber:
        _apply_palette(app, CYBER_TOKENS)
        raw_qss = cyber_qss()
    else:
        _apply_palette(app, palette_tokens())
        raw_qss = app_qss()
    if _SCALE_MANAGER is not None:
        _SCALE_MANAGER.set_base_stylesheet(raw_qss)
    else:
        app.setStyleSheet(raw_qss)
