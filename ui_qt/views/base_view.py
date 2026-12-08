"""Base view and background worker helpers (QThreadPool, never blocks the UI)."""
from __future__ import annotations

import logging
from typing import Any, Callable, Optional

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal
from PySide6.QtWidgets import QFileDialog, QLineEdit, QWidget


class WorkerSignals(QObject):
    finished = Signal(object, object)  # result, error


class Worker(QRunnable):
    """Runs a callable in the global thread pool and reports through a signal."""

    def __init__(self, fn: Callable, args: tuple, kwargs: dict, signals: WorkerSignals):
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs
        self.signals = signals

    def run(self) -> None:  # pragma: no cover - threaded
        try:
            result = self.fn(*self.args, **self.kwargs)
        except Exception as exc:  # noqa: BLE001 - surfaced to the UI
            try:
                self.signals.finished.emit(None, exc)
            except RuntimeError:
                pass
        else:
            try:
                self.signals.finished.emit(result, None)
            except RuntimeError:
                pass


class BaseView(QWidget):
    """Common contract for views connected to :class:`QtAppState`."""

    view_key: str = ""

    def __init__(self, state, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.state = state
        self._jobs: dict[WorkerSignals, Worker] = {}
        try:
            self.state.project_changed.connect(self._on_project_changed)
        except Exception:
            pass

    # ---------------- i18n ----------------
    def t(self, key: str, **kwargs) -> str:
        return self.state.t(key, **kwargs)

    # ---------------- lifecycle ----------------
    def on_show(self) -> None:
        """Called whenever the page becomes visible."""

    def on_project_changed(self) -> None:
        """Called when the active project changes (override in subclasses)."""

    def _on_project_changed(self, *_args) -> None:
        try:
            self.on_project_changed()
        except Exception as exc:
            self.state.log(f"[WARN] Falha ao atualizar view: {exc}", logging.WARNING)

    def dispose(self) -> None:
        try:
            self.state.project_changed.disconnect(self._on_project_changed)
        except Exception:
            pass

    # ---------------- background work ----------------
    def run_bg(self, fn: Callable, *args, done: Optional[Callable[[Any, Optional[Exception]], None]] = None, **kwargs) -> None:
        """Execute ``fn`` in the thread pool; ``done`` runs back on the UI thread."""
        signals = WorkerSignals(self)
        worker = Worker(fn, args, kwargs, signals)

        def _finished(result, error):
            self._jobs.pop(signals, None)
            if done is not None:
                try:
                    done(result, error)
                except Exception as exc:  # noqa: BLE001
                    self.state.log(f"[WARN] Callback falhou: {exc}", logging.WARNING)

        signals.finished.connect(_finished)
        self._jobs[signals] = worker
        QThreadPool.globalInstance().start(worker)

    def report_done(self, error: Optional[Exception], message: str) -> bool:
        """Standard completion handler. Returns True when the job succeeded."""
        if error:
            self.state.log(f"[ERRO] {error}", logging.ERROR)
            self.state.toast(str(error))
            self.state.set_status(str(error))
            return False
        self.state.set_status(message)
        return True

    # ---------------- file dialogs ----------------
    def browse_file(self, line_edit: QLineEdit, title: Optional[str] = None, file_filter: str = "All files (*)") -> str:
        path, _ = QFileDialog.getOpenFileName(self, title or self.t("common.browse"), line_edit.text() or "", file_filter)
        if path:
            line_edit.setText(path)
        return path

    def browse_dir(self, line_edit: QLineEdit, title: Optional[str] = None) -> str:
        path = QFileDialog.getExistingDirectory(self, title or self.t("common.browse"), line_edit.text() or "")
        if path:
            line_edit.setText(path)
        return path

    def save_file(self, line_edit: QLineEdit, title: Optional[str] = None, file_filter: str = "All files (*)") -> str:
        path, _ = QFileDialog.getSaveFileName(self, title or self.t("common.save"), line_edit.text() or "", file_filter)
        if path:
            line_edit.setText(path)
        return path
