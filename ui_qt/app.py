"""Qt application entry point.

The shell lives in :mod:`ui_qt.main_window`; this module only creates the
``QApplication``, applies the theme and shows the splash/main window.
"""
from __future__ import annotations

import sys
from typing import Optional

from PySide6.QtCore import QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication, QSplashScreen

from core.config import APP_NAME, ASSETS_DIR, ensure_app_dirs

from . import theme
from .main_window import IkarioMainWindow, MainWindow

__all__ = ["MainWindow", "IkarioMainWindow", "create_app", "main"]


def create_app(argv: Optional[list[str]] = None) -> QApplication:
    """Create (or reuse) the QApplication, apply the theme and build the window."""
    ensure_app_dirs()
    app = QApplication.instance()
    if app is None:
        app = QApplication(list(argv or []))
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName("Ikario")
    theme.apply_theme(app)
    window = MainWindow()
    app.main_window = window  # type: ignore[attr-defined]
    return app


def main() -> None:
    app = create_app(sys.argv)
    window = getattr(app, "main_window", None)
    if window is not None:
        splash_path = ASSETS_DIR / "ikario-kitchen-splash-preview.png"
        splash = None
        if splash_path.exists():
            splash = QSplashScreen(QPixmap(str(splash_path)))
            splash.show()
            app.processEvents()
        window.show()
        if splash is not None:
            QTimer.singleShot(700, splash.close)
    raise SystemExit(app.exec())
