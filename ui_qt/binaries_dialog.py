"""Modal "Gerenciar Binários": status das ferramentas externas + download com 1 clique."""
from __future__ import annotations

from typing import List, Optional

from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QMessageBox,
    QProgressBar,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from core.binary_manager import TOOL_CATEGORIES

from . import theme
from .widgets import data_table, hint, muted, table_item

CATEGORY_LABELS = {
    "extraction": "Extração",
    "dynamic": "Sparse/Dinâmico",
    "filesystem": "Sistemas de arquivos",
    "boot": "Boot",
    "avb": "AVB",
    "signing": "Assinatura",
    "dependency": "Dependência",
    "runtime": "Runtime",
}

SOURCE_LABELS = {
    "bundled": "empacotado",
    "system": "sistema",
    "missing": "—",
}


class _Signals(QObject):
    progress = Signal(str, int, int)  # tool, done_bytes, total_bytes (0 = desconhecido)
    finished = Signal(object, object)  # result, error


class _Worker(QRunnable):
    def __init__(self, fn, signals: _Signals):
        super().__init__()
        self.fn = fn
        self.signals = signals

    def run(self) -> None:  # pragma: no cover - threaded
        try:
            result = self.fn()
        except Exception as exc:  # noqa: BLE001 - surfaced to the UI
            self.signals.finished.emit(None, exc)
        else:
            self.signals.finished.emit(result, None)


class BinariesDialog(QDialog):
    """Mostra Instalado/Faltando por ferramenta e baixa os faltantes do manifesto."""

    def __init__(self, state, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.state = state
        self.setWindowTitle(state.t("binaries.title"))
        self.setModal(True)
        self.setMinimumSize(820, 520)
        self._signals = _Signals(self)
        self._signals.finished.connect(self._on_finished)
        self._signals.progress.connect(self._on_progress)
        self._build()
        self.refresh_table()

    def _build(self) -> None:
        t = self.state.t
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)

        layout.addWidget(muted(t("binaries.hint")))

        self.table = data_table(
            [t("settings.tool"), t("binaries.category"), t("settings.status"), t("settings.source"), t("settings.path")]
        )
        self.table.setMinimumHeight(330)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        layout.addWidget(self.table)

        self.summary = muted("")
        layout.addWidget(self.summary)
        layout.addWidget(hint(f"{t('settings.manifest')}: {self.state.binaries.manifest_path()}"))

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(True)
        layout.addWidget(self.progress)
        self.progress_label = muted("")
        layout.addWidget(self.progress_label)

        buttons = QHBoxLayout()
        self.refresh_button = theme.make_button(t("common.refresh"), "tonal", "↻")
        self.refresh_button.clicked.connect(self.refresh_table)
        buttons.addWidget(self.refresh_button)

        self.download_missing_button = theme.make_button(t("binaries.download_missing"), "filled", "⇩")
        self.download_missing_button.clicked.connect(lambda: self._start_download(None))
        buttons.addWidget(self.download_missing_button)

        self.download_selected_button = theme.make_button(t("binaries.download_selected"), "outlined", "⇩")
        self.download_selected_button.clicked.connect(self._download_selected)
        buttons.addWidget(self.download_selected_button)

        buttons.addStretch(1)
        close = theme.make_button(t("common.close"), "text")
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        layout.addLayout(buttons)

    # ---------------- tabela ----------------
    def refresh_table(self) -> None:
        statuses = self.state.binaries.status_all()
        self.table.setRowCount(0)
        missing_downloadable = 0
        for status in statuses:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, table_item(status.name))
            category = TOOL_CATEGORIES.get(status.name, "")
            self.table.setItem(row, 1, table_item(CATEGORY_LABELS.get(category, category), theme.MUTED))
            self.table.setItem(
                row,
                2,
                table_item(
                    self.state.t("settings.ok") if status.exists else self.state.t("settings.missing"),
                    theme.SUCCESS if status.exists else theme.ERROR,
                ),
            )
            self.table.setItem(row, 3, table_item(SOURCE_LABELS.get(status.source, status.source), theme.MUTED))
            path_text = str(status.path) if status.path else "-"
            if not status.exists and not self.state.binaries.download_available(status.name):
                path_text = self.state.t("binaries.no_download")
            self.table.setItem(row, 4, table_item(path_text, theme.MUTED))
            if not status.exists and self.state.binaries.download_available(status.name):
                missing_downloadable += 1
        ok = sum(1 for s in statuses if s.exists)
        self.summary.setText(
            self.state.t("binaries.summary", ok=ok, total=len(statuses), missing=missing_downloadable)
        )

    def _selected_tool(self) -> Optional[str]:
        row = self.table.currentRow()
        if row < 0:
            return None
        item = self.table.item(row, 0)
        return item.text() if item else None

    # ---------------- download ----------------
    def _download_selected(self) -> None:
        name = self._selected_tool()
        if not name:
            self.state.toast(self.state.t("binaries.select_tool"))
            return
        status = self.state.binaries.resolve(name)
        if status.exists:
            answer = QMessageBox.question(
                self,
                self.state.t("binaries.title"),
                self.state.t("binaries.redownload_question", name=name),
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
            self._start_download([name], force=True)
            return
        if not self.state.binaries.download_available(name):
            self.state.toast(self.state.t("binaries.no_download"))
            return
        self._start_download([name])

    def _start_download(self, only: Optional[List[str]], force: bool = False) -> None:
        manifest = self.state.binaries.manifest_path()
        if not manifest.exists():
            self.state.toast(self.state.t("binaries.manifest_missing"))
            return
        self._set_busy(True)
        self.progress.setRange(0, 0)  # indeterminado até o total ser conhecido
        self.progress_label.setText(self.state.t("binaries.downloading"))

        def work():
            installed = self.state.binaries.install_from_manifest(
                manifest,
                only=only,
                force=force,
                on_progress=lambda tool, done, total: self._signals.progress.emit(tool, done, total or 0),
            )
            # Complementos sem URL no manifesto: symlinks para ferramentas já
            # instaladas no sistema (Linux) e o shim signapk (Linux/Android).
            installed = list(installed)
            installed.extend(self.state.binaries.link_system_tools())
            shim = self.state.binaries.install_signapk_shim()
            if shim is not None:
                installed.append(shim)
            return installed

        QThreadPool.globalInstance().start(_Worker(work, self._signals))

    def _set_busy(self, busy: bool) -> None:
        for btn in (self.refresh_button, self.download_missing_button, self.download_selected_button):
            btn.setEnabled(not busy)

    def _on_progress(self, tool: str, done: int, total: int) -> None:
        if total > 0:
            if self.progress.maximum() == 0:
                self.progress.setRange(0, 100)
            self.progress.setValue(int(done * 100 / total))
            self.progress_label.setText(f"{tool}: {done // (1024 * 1024)} / {total // (1024 * 1024)} MB")
        else:
            self.progress_label.setText(f"{tool}: {done // (1024 * 1024)} MB")

    def _on_finished(self, result, error) -> None:
        self._set_busy(False)
        self.progress.setRange(0, 100)
        if error:
            self.progress.setValue(0)
            self.progress_label.setText(str(error))
            self.state.toast(str(error))
        else:
            self.progress.setValue(100)
            installed = result or []
            self.progress_label.setText(
                self.state.t("binaries.done", count=len(installed))
            )
            if installed:
                self.state.toast(self.state.t("binaries.done", count=len(installed)))
        self.refresh_table()
        self.state.binaries_changed.emit()
