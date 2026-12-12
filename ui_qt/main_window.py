"""Main window shell: 40px top bar, 64px navigation rail, dense workspace and
a 110px anchored log drawer."""
from __future__ import annotations

import sys
from typing import Dict, Optional, Tuple

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QAction, QPixmap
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
    QPushButton,
    QStackedWidget,
    QStatusBar,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from core.config import APP_NAME, ASSETS_DIR, VERSION, get_platform_key

from . import theme
from .log_console import LogDrawer
from .sidebar import NavigationRail
from .state import QtAppState
from .views import CompileView, DashboardView, ModifyView, ProjectView, ScriptsView, SettingsView
from .widgets import SectionHeader, muted, wrap_scroll

PLATFORM_LABELS = {
    "linux_x64": "Linux x64",
    "windows": "Windows x64",
    "android_arm64": "Android ARM64",
}


def platform_display() -> str:
    key = get_platform_key()
    return PLATFORM_LABELS.get(key, key)


class NewProjectDialog(QDialog):
    """Compact dialog asking for a project name."""

    def __init__(self, state: QtAppState, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.state = state
        self.setWindowTitle(state.t("header.new_project_title"))
        self.setModal(True)
        self.setMinimumWidth(360)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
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


class MainWindow(QMainWindow):
    """Application shell following the compact Material 3 Expressive layout."""

    def __init__(self) -> None:
        super().__init__()
        self.state = QtAppState()
        self.setWindowTitle(f"{APP_NAME} v{VERSION}")
        self.setMinimumSize(980, 620)
        try:
            screen = QApplication.primaryScreen()
            available = screen.availableGeometry() if screen else None
        except Exception:
            available = None
        if available is not None:
            self.resize(
                min(1360, max(980, available.width() - 40)),
                min(900, max(620, available.height() - 40)),
            )
        else:
            self.resize(1280, 800)

        self._updating_projects = False
        self._current_rail = "home"
        self._rail_targets: Dict[str, Tuple[QWidget, QWidget, Optional[int]]] = {}
        self._pages: Dict[int, QWidget] = {}

        self._build_ui()
        self._build_status_bar()
        self._connect_state()
        # Zoom/fonte: atalhos globais + indicador da barra superior.
        self.ui_scale = getattr(QApplication.instance(), "ui_scale", None)
        if self.ui_scale is not None:
            self.ui_scale.bind_shortcuts(self)
            self.ui_scale.scale_changed.connect(self._on_zoom_changed)
        self.state.refresh_projects()
        self._log_startup()
        self.show_rail(self._current_rail)

    # =================================================================
    # Startup
    # =================================================================
    def _log_startup(self) -> None:
        log = self.state.logger
        log.info(f"{APP_NAME} v{VERSION} iniciado")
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

        self.top_bar = self._build_top_bar()
        root.addWidget(self.top_bar)

        body = QWidget()
        body_layout = QHBoxLayout(body)
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        self.rail = NavigationRail(self.state)
        self.rail.changed.connect(self.show_rail)
        body_layout.addWidget(self.rail)

        workspace = QWidget()
        workspace_layout = QVBoxLayout(workspace)
        workspace_layout.setContentsMargins(0, 0, 0, 0)
        workspace_layout.setSpacing(0)

        self.stack = QStackedWidget()
        self._build_pages()
        workspace_layout.addWidget(self.stack, 1)

        self.log_drawer = LogDrawer(self.state, expanded=True)
        workspace_layout.addWidget(self.log_drawer)
        body_layout.addWidget(workspace, 1)
        root.addWidget(body, 1)

        self.setCentralWidget(central)

    def _build_top_bar(self) -> QFrame:
        t = self.state.t
        bar = QFrame()
        bar.setObjectName("TopBar")
        bar.setFixedHeight(40)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(6, 0, 6, 0)
        layout.setSpacing(6)

        # ---- Left: app icon + compact title ----
        icon_path = ASSETS_DIR / "icons" / "uka-kitchen-32.png"
        if icon_path.exists():
            logo = QLabel()
            pixmap = QPixmap(str(icon_path))
            logo.setPixmap(
                pixmap.scaled(
                    20,
                    20,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
            layout.addWidget(logo)
        title = QLabel(APP_NAME)
        title.setObjectName("AppTitle")
        layout.addWidget(title)
        version = QLabel(f"v{VERSION}")
        version.setObjectName("AppVersion")
        layout.addWidget(version)

        layout.addStretch(1)

        # ---- Centre: project selector + square actions ----
        project_label = QLabel(f"{t('header.project')}:")
        project_label.setObjectName("Muted")
        project_label.setStyleSheet("font-size: 11px;")
        layout.addWidget(project_label)

        self.project_selector = QComboBox()
        self.project_selector.setFixedHeight(24)
        self.project_selector.setMinimumWidth(150)
        self.project_selector.setMaximumWidth(220)
        self.project_selector.currentIndexChanged.connect(self._project_selected)
        layout.addWidget(self.project_selector)

        self._square_button(layout, "+", t("header.new_project"), self._new_project)
        self._square_button(layout, "↻", t("common.refresh"), self._refresh_projects)
        self._square_button(layout, "🗑", "Limpar / excluir projeto", self._delete_project)

        layout.addStretch(1)

        # ---- Right: binaries pill, settings, platform ----
        self.health_badge = QLabel("")
        self.health_badge.setObjectName("PillBadge")
        layout.addWidget(self.health_badge)
        self._refresh_health()

        # Indicador rápido de zoom (menu de presets + atalhos Ctrl +/-/0).
        self.zoom_button = QToolButton()
        self.zoom_button.setObjectName("IconButton")
        self.zoom_button.setToolTip(t("ui.zoom"))
        self.zoom_button.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.zoom_button.setCursor(Qt.CursorShape.PointingHandCursor)
        zoom_menu = QMenu(self.zoom_button)
        for preset in (80, 90, 100, 110, 125, 150, 175, 200):
            action = QAction(f"{preset}%", self.zoom_button)
            action.triggered.connect(lambda _c=False, v=preset: self._set_zoom(v))
            zoom_menu.addAction(action)
        zoom_menu.addSeparator()
        reset_action = QAction(t("ui.reset"), self.zoom_button)
        reset_action.triggered.connect(lambda _c=False: self._set_zoom(100))
        zoom_menu.addAction(reset_action)
        self.zoom_button.setMenu(zoom_menu)
        _mgr = getattr(QApplication.instance(), "ui_scale", None)
        self.zoom_button.setText(f"🔍 {_mgr.zoom_percent if _mgr else 100}%")
        layout.addWidget(self.zoom_button)

        settings_button = theme.make_button("⚙", "text")
        settings_button.setObjectName("IconButton")
        settings_button.setToolTip(t("nav.settings"))
        settings_button.setFixedSize(26, 26)
        settings_button.clicked.connect(lambda: self.show_rail("settings"))
        layout.addWidget(settings_button)

        self.platform_badge = QLabel(platform_display())
        self.platform_badge.setObjectName("PlatformBadge")
        layout.addWidget(self.platform_badge)
        return bar

    def _square_button(self, layout: QHBoxLayout, glyph: str, tooltip: str, callback) -> QPushButton:
        button = theme.make_button(glyph, "text")
        button.setObjectName("IconButton")
        button.setToolTip(tooltip)
        button.setFixedSize(26, 26)
        button.clicked.connect(lambda _=False: callback())
        layout.addWidget(button)
        return button

    def _build_pages(self) -> None:
        self.dashboard = DashboardView(self.state)
        self.dashboard.new_project_requested.connect(self._new_project)
        self.project_view = ProjectView(self.state)
        self.modify_view = ModifyView(self.state)
        self.compile_view = CompileView(self.state)
        self.scripts_view = ScriptsView(self.state)
        self.settings_view = SettingsView(self.state)
        self.dashboard.navigate_requested.connect(self.show_rail)

        pages = {
            "dashboard": (self.dashboard, False),
            "project": (self.project_view, True),
            "modify": (self.modify_view, True),
            "compile": (self.compile_view, True),
            "scripts": (self.scripts_view, True),
            "settings": (self.settings_view, True),
        }
        for _key, (widget, scroll) in pages.items():
            page = wrap_scroll(widget) if scroll else widget
            self._pages[id(widget)] = page
            self.stack.addWidget(page)

        self._rail_targets = {
            "home": (self._pages[id(self.dashboard)], self.dashboard, None),
            "extract": (self._pages[id(self.project_view)], self.project_view, 0),
            "partitions": (self._pages[id(self.project_view)], self.project_view, 1),
            "files": (self._pages[id(self.project_view)], self.project_view, 3),
            "boot": (self._pages[id(self.compile_view)], self.compile_view, 1),
            "debloater": (self._pages[id(self.modify_view)], self.modify_view, 0),
            "build": (self._pages[id(self.compile_view)], self.compile_view, 0),
            "settings": (self._pages[id(self.settings_view)], self.settings_view, None),
            # Kept reachable programmatically without a rail destination.
            "scripts": (self._pages[id(self.scripts_view)], self.scripts_view, None),
        }

    def _build_status_bar(self) -> None:
        bar = QStatusBar()
        bar.setSizeGripEnabled(False)
        self.status_label = QLabel(self.state.status_text)
        self.status_label.setObjectName("Muted")
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedSize(140, 6)
        bar.addWidget(self.status_label, 1)
        bar.addPermanentWidget(self.progress_bar)
        self.setStatusBar(bar)

    # =================================================================
    # State wiring
    # =================================================================
    def _connect_state(self) -> None:
        self.state.binaries_changed.connect(self._refresh_health)
        self.state.projects_changed.connect(self._refresh_project_selector)
        self.state.project_changed.connect(self._project_changed)
        self.state.toast_requested.connect(self._show_toast)
        self.state.status_changed.connect(self._on_status)
        self.state.progress_changed.connect(self._on_progress)
        self.state.locale_changed.connect(self._on_locale_changed)

    def _refresh_project_selector(self) -> None:
        if not hasattr(self, "project_selector"):
            return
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

    def _refresh_projects(self) -> None:
        self.state.refresh_projects()
        self._refresh_health()

    def _project_selected(self, _index: int) -> None:
        if self._updating_projects or not self.project_selector.isEnabled():
            return
        name = self.project_selector.currentText()
        if name and (self.state.current_project is None or self.state.current_project.name != name):
            self.state.select_project(name)

    def _project_changed(self, project) -> None:
        self._refresh_project_selector()
        self._refresh_health()
        if project is not None:
            self.setWindowTitle(f"{APP_NAME} v{VERSION} · {project.name}")
        else:
            self.setWindowTitle(f"{APP_NAME} v{VERSION}")

    def _refresh_health(self) -> None:
        if not hasattr(self, "health_badge"):
            return
        try:
            ok, total = self.state.binary_counts()
        except Exception:
            ok, total = 0, 0
        if total and ok == total:
            self.health_badge.setText(f"● {ok}/{total} Binários OK")
            theme.pill_style(self.health_badge, theme.SUCCESS)
        else:
            self.health_badge.setText(f"● {ok}/{total} Binários")
            theme.pill_style(self.health_badge, theme.WARNING)

    def _set_zoom(self, percent: int) -> None:
        if self.ui_scale is not None:
            self.ui_scale.set_zoom(percent)

    def _on_zoom_changed(self, zoom: int, _base_pt: int = 0, _family: str = "") -> None:
        if hasattr(self, "zoom_button"):
            self.zoom_button.setText(f"🔍 {zoom}%")

    def _on_status(self, text: str) -> None:
        self.status_label.setText(text)

    def _on_progress(self, value: float) -> None:
        self.progress_bar.setValue(int(max(0.0, min(1.0, value)) * 100))

    def _show_toast(self, message: str) -> None:
        self.statusBar().showMessage(message, 6000)

    def _on_locale_changed(self, locale: str) -> None:
        self.statusBar().showMessage(f"{self.state.t('settings.language')}: {locale}", 4000)
        QTimer.singleShot(0, self._rebuild_ui)

    # =================================================================
    # Navigation
    # =================================================================
    def show_rail(self, key: str) -> None:
        target = self._rail_targets.get(key)
        if target is None:
            return
        page, widget, tab = target
        self._current_rail = key
        self.state.current_view = key
        self.stack.setCurrentWidget(page)
        self.rail.select(key)
        if tab is not None:
            tabs = getattr(widget, "tabs", None)
            if tabs is not None and 0 <= tab < tabs.count():
                tabs.setCurrentIndex(tab)
        if hasattr(widget, "on_show"):
            widget.on_show()

    # =================================================================
    # Top bar actions
    # =================================================================
    def _new_project(self) -> None:
        dialog = NewProjectDialog(self.state, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        name = dialog.project_name()
        try:
            self.state.create_project(name)
            self.state.toast(f"{self.state.t('dashboard.created')}: {name}")
        except Exception as exc:
            QMessageBox.warning(self, self.state.t("header.new_project_title"), str(exc))

    def _delete_project(self) -> None:
        project = self.state.current_project
        if project is None:
            self.state.toast(self.state.t("dashboard.no_projects"))
            return
        answer = QMessageBox.question(
            self,
            "Limpar / excluir projeto",
            f"Excluir o projeto “{project.name}” e todos os seus arquivos?",
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.state.delete_project(project.name)
            self.state.toast(f"{project.name}: projeto excluído")
        except Exception as exc:
            QMessageBox.warning(self, "Limpar / excluir projeto", str(exc))

    # =================================================================
    # Locale rebuild
    # =================================================================
    def _rebuild_ui(self) -> None:
        current = self._current_rail
        for widget in (self.dashboard, self.project_view, self.modify_view, self.compile_view, self.scripts_view, self.settings_view):
            dispose = getattr(widget, "dispose", None)
            if callable(dispose):
                try:
                    dispose()
                except Exception:
                    pass
        try:
            self.log_drawer.dispose()
        except Exception:
            pass
        old = self.takeCentralWidget()
        self._rail_targets = {}
        self._pages = {}
        self._build_ui()
        self.state.refresh_projects()
        self.show_rail(current if current in self._rail_targets else "partitions")
        if old is not None:
            old.deleteLater()

    def closeEvent(self, event) -> None:  # noqa: N802 - Qt override
        for widget in (self.dashboard, self.project_view, self.modify_view, self.compile_view, self.scripts_view, self.settings_view):
            dispose = getattr(widget, "dispose", None)
            if callable(dispose):
                try:
                    dispose()
                except Exception:
                    pass
        try:
            self.log_drawer.dispose()
        except Exception:
            pass
        super().closeEvent(event)

