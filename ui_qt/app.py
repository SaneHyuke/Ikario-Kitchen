"""Main window and Qt application entry point.

The shell mirrors the old Flet layout: header on top, MIO-style sidebar on the
left, a stacked content area, the project inspector on the right and the
collapsible log console at the bottom.  Long-running core work always runs in
the thread pool (see ``views.base_view``).
"""
from __future__ import annotations

import sys
from pathlib import Path
from typing import Dict, Optional

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QSplashScreen,
    QPushButton,
    QStackedWidget,
    QStatusBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from core.config import APP_NAME, ASSETS_DIR, VERSION, ensure_app_dirs

from . import theme
from .log_console import LogConsole
from .sidebar import Sidebar
from .state import QtAppState
from .views import CompileView, DashboardView, ModifyView, ProjectView, ScriptsView, SettingsView
from .widgets import InspectorPanel, SectionHeader, StatusBadge, TonalIcon, muted, wrap_scroll

# Group key -> leaf view aliases (kept compatible with the Flet navigation).
GROUP_VIEWS: Dict[str, tuple[str, ...]] = {
    "start": ("dashboard", "start"),
    "project": ("project", "extractor", "partitions", "super", "explorer", "files"),
    "modify": ("modify", "tweaks", "patching", "csc"),
    "compile": ("compile", "build", "boot"),
    "scripts": ("scripts",),
    "settings": ("settings",),
}


def group_for(view_key: str) -> str:
    for group, keys in GROUP_VIEWS.items():
        if view_key == group or view_key in keys:
            return group
    return "start"


class NewProjectDialog(QDialog):
    """Small M3 dialog asking for a project name."""

    def __init__(self, state: QtAppState, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.state = state
        self.setWindowTitle(state.t("header.new_project_title"))
        self.setModal(True)
        self.setMinimumWidth(420)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)
        layout.addWidget(SectionHeader(state.t("header.new_project_title"), glyph="+"))
        layout.addWidget(muted(state.t("header.new_project_hint")))
        self.name_edit = QLineEdit()
        self.name_edit.setPlaceholderText(state.t("header.project_name"))
        self.name_edit.returnPressed.connect(self.accept)
        layout.addWidget(self.name_edit)
        self.error_label = QLabel("")
        self.error_label.setStyleSheet(f"color: {theme.ERROR}; font-size: 11px;")
        self.error_label.hide()
        layout.addWidget(self.error_label)
        buttons = QHBoxLayout()
        buttons.addStretch(1)
        cancel = theme.make_button(state.t("common.cancel"), "text")
        cancel.clicked.connect(self.reject)
        create = theme.make_button(state.t("common.create"), "filled", "+")
        create.clicked.connect(self.accept)
        buttons.addWidget(cancel)
        buttons.addWidget(create)
        layout.addLayout(buttons)

    def project_name(self) -> str:
        return self.name_edit.text().strip()

    def accept(self) -> None:  # noqa: D401 - Qt override
        if not self.project_name():
            self.error_label.setText(self.state.t("dashboard.name_required"))
            self.error_label.show()
            return
        super().accept()


class IkarioMainWindow(QMainWindow):
    """Application shell."""

    def __init__(self) -> None:
        super().__init__()
        self.state = QtAppState()
        self.setWindowTitle(f"{APP_NAME} v{VERSION}")
        # Fit the window to the available screen (1366x768 laptops would clip
        # a fixed 1360x900 window).
        try:
            screen = QApplication.primaryScreen()
            available = screen.availableGeometry() if screen else None
        except Exception:
            available = None
        if available is not None:
            self.resize(
                min(1360, max(760, available.width() - 40)),
                min(900, max(560, available.height() - 40)),
            )
        else:
            self.resize(1360, 900)
        self.setMinimumSize(760, 560)
        self._inspector_pref = True
        self._updating_projects = False
        self._group_widgets: Dict[str, QWidget] = {}
        self._current_group = "start"

        self._build_ui()
        self._connect_state()
        self.state.refresh_projects()
        self._log_startup()
        self.show_group("start")

    def _log_startup(self) -> None:
        """Registra no console as informações úteis de inicialização."""
        log = self.state.logger
        log.info(f"Ikario Kitchen v{VERSION} iniciado")
        log.info(f"Plataforma: {sys.platform} | Python {sys.version.split()[0]}")
        log.info(f"Projetos encontrados: {len(self.state.projects)}")
        try:
            ok, total = self.state.binary_counts()
            log.info(f"Binários disponíveis: {ok}/{total}")
        except Exception:
            pass
        if self.state.current_project:
            log.info(f"Projeto ativo: {self.state.current_project.name}")

    # =================================================================
    # Construction
    # =================================================================
    def _build_ui(self) -> None:
        central = QWidget()
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.header = self._build_header()
        root.addWidget(self.header)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        self.sidebar = Sidebar(self.state)
        self.sidebar.changed.connect(self.show_group)
        body.addWidget(self.sidebar)

        self.stack = QStackedWidget()
        self._build_pages()
        body.addWidget(self.stack, 1)

        self.inspector = InspectorPanel(self.state)
        self.inspector.navigate.connect(self.show_group)
        body.addWidget(self.inspector)
        root.addLayout(body, 1)

        self.log_console = LogConsole(self.state, expanded=False)
        root.addWidget(self.log_console)

        self.setCentralWidget(central)
        self._build_status_bar()
        self._apply_responsive()

    def _build_header(self) -> QFrame:
        t = self.state.t
        header = QFrame()
        header.setObjectName("HeaderBar")
        layout = QHBoxLayout(header)
        layout.setContentsMargins(14, 8, 14, 8)
        layout.setSpacing(10)

        icon_path = ASSETS_DIR / "icons" / "ikario-kitchen-32.png"
        if icon_path.exists():
            logo = QLabel()
            pixmap = QPixmap(str(icon_path))
            logo.setPixmap(pixmap.scaled(32, 32, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
            layout.addWidget(logo)
        else:
            layout.addWidget(TonalIcon("✦", theme.TERTIARY, 36))

        title_column = QVBoxLayout()
        title_column.setSpacing(0)
        title = QLabel(APP_NAME)
        title.setStyleSheet("font-size: 17px; font-weight: 700;")
        title_column.addWidget(title)
        subtitle = muted(f"v{VERSION}")
        subtitle.setToolTip(f"{t('header.subtitle')} · v{VERSION}")
        title_column.addWidget(subtitle)
        layout.addLayout(title_column)

        project_label = QLabel(t("header.project_active"))
        project_label.setObjectName("Muted")
        layout.addWidget(project_label)
        self.project_selector = QComboBox()
        self.project_selector.setMinimumWidth(190)
        self.project_selector.setMaximumWidth(240)
        self.project_selector.currentIndexChanged.connect(self._project_selected)
        layout.addWidget(self.project_selector)

        new_project = theme.make_button(t("header.new_project"), "tonal", "+")
        new_project.clicked.connect(self._new_project)
        layout.addWidget(new_project)
        layout.addStretch(1)

        ok, total = self.state.binary_counts()
        self.health_badge = StatusBadge(f"{ok}/{total}", theme.SUCCESS if ok == total else theme.WARNING)
        layout.addWidget(self.health_badge)
        platform_label = QLabel(self.state.binaries.platform_key)
        platform_label.setObjectName("Muted")
        layout.addWidget(platform_label)

        self.language_button = QToolButton()
        self.language_button.setText(self.state.i18n.locale.upper())
        self.language_button.setToolTip(t("header.language"))
        self.language_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self.language_button)
        for code in self.state.i18n.available_locales():
            action = menu.addAction(code)
            action.triggered.connect(lambda _=False, value=code: self.state.set_locale(value))
        self.language_button.setMenu(menu)
        layout.addWidget(self.language_button)

        logs_holder = QWidget()
        logs_layout = QHBoxLayout(logs_holder)
        logs_layout.setContentsMargins(0, 0, 0, 0)
        logs_layout.setSpacing(4)
        self.logs_button = QToolButton()
        self.logs_button.setText("≡")
        self.logs_button.setToolTip(t("header.logs"))
        self.logs_button.clicked.connect(self._toggle_logs)
        self.logs_badge = QLabel("")
        self.logs_badge.setObjectName("LogBadge")
        self.logs_badge.hide()
        logs_layout.addWidget(self.logs_button)
        logs_layout.addWidget(self.logs_badge)
        layout.addWidget(logs_holder)

        self.inspector_button = QToolButton()
        self.inspector_button.setText("◫")
        self.inspector_button.setToolTip(t("header.inspector"))
        self.inspector_button.setCheckable(True)
        self.inspector_button.setChecked(True)
        self.inspector_button.toggled.connect(self._toggle_inspector)
        layout.addWidget(self.inspector_button)
        return header

    def _build_pages(self) -> None:
        self.dashboard = DashboardView(self.state)
        self.project_view = ProjectView(self.state)
        self.modify_view = ModifyView(self.state)
        self.compile_view = CompileView(self.state)
        self.scripts_view = ScriptsView(self.state)
        self.settings_view = SettingsView(self.state)
        self._group_widgets = {
            "start": self.dashboard,
            "project": self.project_view,
            "modify": self.modify_view,
            "compile": self.compile_view,
            "scripts": self.scripts_view,
            "settings": self.settings_view,
        }
        # Cada grupo vive numa área rolável: nenhuma página força a janela a
        # crescer além da tela em resoluções pequenas (ex.: 1366x768).
        self._group_pages: Dict[str, QWidget] = {}
        for group, widget in self._group_widgets.items():
            page = wrap_scroll(widget)
            self._group_pages[group] = page
            self.stack.addWidget(page)
        self.dashboard.navigate_requested.connect(self.show_group)

    def _build_status_bar(self) -> None:
        bar = QStatusBar()
        self.status_label = QLabel(self.state.status_text)
        self.status_label.setObjectName("Muted")
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setFixedWidth(180)
        bar.addWidget(self.status_label, 1)
        bar.addPermanentWidget(self.progress_bar)
        self.setStatusBar(bar)

    # =================================================================
    # State wiring
    # =================================================================
    def _connect_state(self) -> None:
        self.state.projects_changed.connect(self._refresh_project_selector)
        self.state.project_changed.connect(self._project_changed)
        self.state.log_added.connect(self._on_log)
        self.state.toast_requested.connect(self._show_toast)
        self.state.status_changed.connect(self._on_status)
        self.state.progress_changed.connect(self._on_progress)
        self.state.locale_changed.connect(self._on_locale_changed)

    def _refresh_project_selector(self) -> None:
        self._updating_projects = True
        try:
            self.project_selector.clear()
            names = [p.name for p in self.state.projects]
            if not names:
                self.project_selector.addItem(self.state.t("dashboard.no_projects_short"))
                self.project_selector.setEnabled(False)
            else:
                self.project_selector.setEnabled(True)
                self.project_selector.addItems(names)
                current = self.state.current_project.name if self.state.current_project else names[0]
                index = self.project_selector.findText(current)
                self.project_selector.setCurrentIndex(max(0, index))
        finally:
            self._updating_projects = False

    def _project_selected(self, _index: int) -> None:
        if self._updating_projects or not self.project_selector.isEnabled():
            return
        name = self.project_selector.currentText()
        if name and (self.state.current_project is None or self.state.current_project.name != name):
            self.state.select_project(name)

    def _project_changed(self, project) -> None:
        self._refresh_project_selector()
        self.inspector.refresh()
        if project is not None:
            self.setWindowTitle(f"{APP_NAME} v{VERSION} · {project.name}")

    def _on_log(self, _line: str) -> None:
        count = self.state.unread_logs
        self.logs_badge.setText(str(count) if count else "")
        self.logs_badge.setVisible(count > 0)

    def _show_toast(self, message: str) -> None:
        self.statusBar().showMessage(message, 6000)

    def _on_status(self, text: str) -> None:
        self.status_label.setText(text)

    def _on_progress(self, value: float) -> None:
        self.progress_bar.setValue(int(max(0.0, min(1.0, value)) * 100))

    def _on_locale_changed(self, locale: str) -> None:
        self.statusBar().showMessage(f"{self.state.t('settings.language')}: {locale}", 4000)
        QTimer.singleShot(0, self._rebuild_ui)

    # =================================================================
    # Navigation
    # =================================================================
    def show_group(self, key: str) -> None:
        group = group_for(key)
        widget = self._group_widgets.get(group)
        if widget is None:
            return
        self._current_group = group
        self.state.current_view = group
        page = getattr(self, "_group_pages", {}).get(group, widget)
        self.stack.setCurrentWidget(page)
        self.sidebar.select(group)
        if hasattr(widget, "on_show"):
            widget.on_show()

    # =================================================================
    # Header actions
    # =================================================================
    def _new_project(self) -> None:
        dialog = NewProjectDialog(self.state, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        name = dialog.project_name()
        try:
            self.state.create_project(name)
            self.state.toast(f"{self.state.t('dashboard.created')}: {name}")
            self.show_group("start")
        except Exception as exc:
            QMessageBox.warning(self, self.state.t("header.new_project_title"), str(exc))

    def _toggle_logs(self) -> None:
        self.log_console.toggle()
        self.state.mark_logs_read()
        self.logs_badge.hide()

    def _toggle_inspector(self, checked: bool) -> None:
        self._inspector_pref = bool(checked)
        self._apply_responsive()

    # =================================================================
    # Responsive layout
    # =================================================================
    def _apply_responsive(self) -> None:
        width = self.width()
        self.sidebar.set_compact(width < 900)
        self.inspector.setVisible(self._inspector_pref and width >= 1100)

    def resizeEvent(self, event) -> None:  # noqa: N802 - Qt override
        super().resizeEvent(event)
        self._apply_responsive()

    # =================================================================
    # Locale rebuild
    # =================================================================
    def _rebuild_ui(self) -> None:
        current = self._current_group
        for widget in set(self._group_widgets.values()):
            dispose = getattr(widget, "dispose", None)
            if callable(dispose):
                try:
                    dispose()
                except Exception:
                    pass
        try:
            self.log_console.dispose()
        except Exception:
            pass
        old = self.takeCentralWidget()
        self._group_widgets = {}
        self._build_ui()
        self.state.refresh_projects()
        self.show_group(current)
        if old is not None:
            old.deleteLater()

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt override
        for widget in set(self._group_widgets.values()):
            dispose = getattr(widget, "dispose", None)
            if callable(dispose):
                try:
                    dispose()
                except Exception:
                    pass
        try:
            self.log_console.dispose()
        except Exception:
            pass
        super().closeEvent(event)


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------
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
    window = IkarioMainWindow()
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
