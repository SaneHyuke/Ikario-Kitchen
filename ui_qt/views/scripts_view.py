"""Script manager: lists scripts/ and runs them with QProcess in a QThread."""
from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Dict, List, Optional

from PySide6.QtCore import QMetaObject, QObject, QProcess, QProcessEnvironment, QThread, Qt, Signal, Slot
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)

from .. import theme
from ..widgets import Card, SectionHeader, muted, path_row
from .base_view import BaseView


def _parse_header(path: Path) -> Dict[str, str]:
    meta: Dict[str, str] = {}
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as handle:
            for line in handle:
                if not line.lstrip().startswith("#"):
                    break
                text = line.lstrip("# ").strip()
                if ":" not in text:
                    continue
                key, value = text.split(":", 1)
                key = key.strip().lower().replace(" ", "_")
                if key in ("script_name", "description", "author", "version"):
                    meta[key] = value.strip()
    except Exception:
        pass
    return meta


class ScriptRunner(QObject):
    """Owns a QProcess created inside the worker thread."""

    output = Signal(str)
    finished = Signal(int)

    def __init__(self, path: Path, cwd: Path, env: Dict[str, str]):
        super().__init__()
        self._path = path
        self._cwd = cwd
        self._env = env
        self._proc: Optional[QProcess] = None

    @Slot()
    def start(self) -> None:
        proc = QProcess()
        self._proc = proc
        environment = QProcessEnvironment()
        for key, value in self._env.items():
            environment.insert(key, str(value))
        proc.setProcessEnvironment(environment)
        proc.setWorkingDirectory(str(self._cwd))
        proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        proc.readyReadStandardOutput.connect(self._read_output)
        proc.finished.connect(self._on_finished)
        proc.errorOccurred.connect(self._on_error)
        proc.start("bash", [str(self._path)])

    @Slot()
    def _read_output(self) -> None:
        if self._proc is None:
            return
        data = bytes(self._proc.readAllStandardOutput()).decode("utf-8", "replace")
        if data:
            self.output.emit(data)

    @Slot()
    def stop(self) -> None:
        if self._proc is not None:
            self._proc.kill()

    def _on_finished(self, code: int, _status) -> None:
        self.finished.emit(int(code))
        if self._proc is not None:
            self._proc.deleteLater()
            self._proc = None

    def _on_error(self, error) -> None:
        self.output.emit(f"QProcess error: {error}\n")
        if error == QProcess.ProcessError.FailedToStart:
            self.finished.emit(-1)


class ScriptsView(BaseView):
    view_key = "scripts"

    def __init__(self, state, parent: Optional[QWidget] = None):
        super().__init__(state, parent)
        self._thread: Optional[QThread] = None
        self._runner: Optional[ScriptRunner] = None
        self._build()
        self.refresh()

    def _build(self) -> None:
        t = self.t
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(12)

        content = QWidget()
        column = QVBoxLayout(content)
        column.setContentsMargins(18, 16, 18, 18)
        column.setSpacing(12)

        column.addWidget(SectionHeader(t("crb.script_manager"), glyph="⌘", big=True))

        dir_card = Card()
        self.script_dir = QLineEdit("scripts")
        dir_card.add(path_row(self.script_dir, lambda: self.browse_dir(self.script_dir)))
        refresh = theme.make_button(t("common.refresh"), "tonal", "↻")
        refresh.clicked.connect(self.refresh)
        dir_card.add(refresh)
        column.addWidget(dir_card)

        list_card = Card()
        list_card.add(SectionHeader(t("crb.scripts"), glyph="▤"))
        self.script_list = QListWidget()
        self.script_list.setMinimumHeight(220)
        self.script_list.currentItemChanged.connect(lambda *_args: self._show_header())
        self.script_list.itemDoubleClicked.connect(lambda item: self._run_script(item))
        list_card.add(self.script_list)
        self.script_header = muted("")
        list_card.add(self.script_header)

        run_row = QHBoxLayout()
        self.run_button = theme.make_button(t("crb.run"), "filled", "▶")
        self.run_button.clicked.connect(self._run_selected)
        run_row.addWidget(self.run_button)
        self.script_status = muted("")
        run_row.addWidget(self.script_status, 1)
        list_card.add_layout(run_row)
        column.addWidget(list_card)

        output_card = Card()
        output_card.add(SectionHeader(self.t("scripts.output"), glyph="≡"))
        self.script_output = QPlainTextEdit()
        self.script_output.setReadOnly(True)
        self.script_output.setFont(theme.font(9, mono=True))
        self.script_output.setMinimumHeight(200)
        output_card.add(self.script_output)
        column.addWidget(output_card)
        column.addStretch(1)

        layout.addWidget(content)

    # ---------------- listing ----------------
    def refresh(self) -> None:
        self.script_list.clear()
        folder = Path(self.script_dir.text().strip() or "scripts").expanduser()
        scripts: List[Path] = sorted(p for p in folder.glob("*.sh") if p.is_file()) if folder.exists() else []
        if not scripts:
            item = QListWidgetItem(self.t("crb.no_scripts"))
            item.setFlags(Qt.ItemFlag.NoItemFlags)
            self.script_list.addItem(item)
            return
        for path in scripts:
            meta = _parse_header(path)
            name = meta.get("script_name") or path.stem
            subtitle = " | ".join(part for part in (meta.get("description", ""), meta.get("author", ""), meta.get("version", "")) if part)
            item = QListWidgetItem(f"{name}  ·  {subtitle}" if subtitle else name)
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            item.setToolTip(str(path))
            self.script_list.addItem(item)

    def _show_header(self) -> None:
        item = self.script_list.currentItem()
        path = item.data(Qt.ItemDataRole.UserRole) if item else None
        if not path:
            self.script_header.setText("")
            return
        meta = _parse_header(Path(str(path)))
        lines = [f"{key}: {value}" for key, value in meta.items()]
        self.script_header.setText("\n".join(lines) or str(path))

    # ---------------- execution ----------------
    def _run_selected(self) -> None:
        item = self.script_list.currentItem()
        if item is None:
            self.state.toast(self.t("files.select_item"))
            return
        self._run_script(item)

    def _run_script(self, item: QListWidgetItem) -> None:
        path = item.data(Qt.ItemDataRole.UserRole)
        if not path:
            return
        if self._thread is not None and self._thread.isRunning():
            self.state.toast(self.t("crb.running"))
            return
        project = self.state.current_project
        if project is None:
            self.state.toast(self.t("crb.select_project_first"))
            return

        script = Path(str(path)).resolve()
        self.script_output.clear()
        self.script_status.setText(f"{self.t('crb.running')}: {script.name}")
        self.state.log(f"[..] {self.t('crb.running')}: {script.name}", logging.INFO)
        self.state.set_progress(0.2)
        self.run_button.setEnabled(False)

        env = os.environ.copy()
        env.update(
            {
                "CRB_PROJECT": project.name,
                "CRB_PROJECT_DIR": str(project.dir),
                "CRB_APP_ROOT": str(Path(__file__).resolve().parents[2]),
                "CRB_SCRIPTS_DIR": str((Path(self.script_dir.text().strip() or "scripts")).resolve()),
            }
        )

        thread = QThread(self)
        runner = ScriptRunner(script, project.dir, env)
        runner.moveToThread(thread)
        thread.started.connect(runner.start)
        runner.output.connect(self._append_output)
        runner.finished.connect(self._script_finished)
        runner.finished.connect(thread.quit)
        runner.finished.connect(runner.deleteLater)
        thread.finished.connect(thread.deleteLater)
        thread.finished.connect(self._thread_finished)
        self._thread = thread
        self._runner = runner
        thread.start()

    def _append_output(self, text: str) -> None:
        from PySide6.QtGui import QTextCursor

        self.script_output.moveCursor(QTextCursor.MoveOperation.End)
        self.script_output.insertPlainText(text)
        self.script_output.ensureCursorVisible()

    def _script_finished(self, code: int) -> None:
        self.state.set_progress(1.0)
        self.script_status.setText(f"{self.t('crb.finished')} (exit {code})")
        self.state.log(f"[OK] script {self.t('crb.finished')} (exit {code})", logging.INFO)
        self.run_button.setEnabled(True)

    def _thread_finished(self) -> None:
        self._thread = None
        self._runner = None

    def dispose(self) -> None:
        thread = self._thread
        if thread is not None and thread.isRunning():
            if self._runner is not None:
                try:
                    QMetaObject.invokeMethod(self._runner, "stop", Qt.ConnectionType.BlockingQueuedConnection)
                except Exception:
                    pass
            thread.quit()
            thread.wait(3000)
        super().dispose()
