"""Dense partition workspace: 28px summary bar + compact partition table."""
from __future__ import annotations

import logging
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices, QFont
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QVBoxLayout,
    QWidget,
)

from .. import theme
from ..widgets import FsBadge, action_row, data_table, human_size, table_item
from .base_view import BaseView

BOOT_NAMES = {"boot", "init_boot", "vendor_boot", "recovery", "dtbo", "vbmeta", "vendor_kernel_boot"}


class DashboardView(BaseView):
    """Central partition table with quick actions for system and boot images."""

    view_key = "dashboard"
    navigate_requested = Signal(str)

    def __init__(self, state, parent: Optional[QWidget] = None):
        super().__init__(state, parent)
        self._build()
        self.state.projects_changed.connect(self.refresh)
        self.state.progress_changed.connect(self._on_progress)
        self.refresh()

    # ---------------- construction ----------------
    def _build(self) -> None:
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        outer.addWidget(self._build_summary_bar())
        self.table = data_table(
            [
                self.t("dashboard.partition_name"),
                self.t("dashboard.partition_fs"),
                self.t("dashboard.partition_size"),
                self.t("dashboard.partition_status"),
                self.t("dashboard.partition_actions"),
            ],
            row_height=34,
        )
        self.table.setObjectName("PartitionTable")
        self.table.setShowGrid(False)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed)
        header.setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setColumnWidth(1, 74)
        self.table.setColumnWidth(2, 92)
        self.table.setColumnWidth(3, 108)
        outer.addWidget(self.table, 1)

    def _build_summary_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("SummaryBar")
        bar.setFixedHeight(28)
        layout = QHBoxLayout(bar)
        layout.setContentsMargins(8, 0, 6, 0)
        layout.setSpacing(5)

        self.total_value = self._summary_pair(layout, "Tamanho Total:")
        self._summary_sep(layout)
        self.active_value = self._summary_pair(layout, "Partições Ativas:")
        self._summary_sep(layout)
        self.output_value = self._summary_pair(layout, "Saída:")
        layout.addStretch(1)

        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setFixedSize(80, 8)
        layout.addWidget(self.progress_bar)

        self._icon_button(layout, "↻", self.t("common.refresh"), self.refresh)
        self._icon_button(layout, "⇧", self.t("modern.load_firmware"), self._load_firmware)
        self._icon_button(layout, "▶", self.t("modern.start_process"), self._start_process)
        self._icon_button(layout, "✓", self.t("modern.save_project"), self._save_project)
        self._icon_button(layout, "⌫", self.t("common.clean"), self._clean_project)
        return bar

    def _summary_pair(self, layout: QHBoxLayout, caption: str) -> QLabel:
        label = QLabel(caption)
        label.setObjectName("SummaryText")
        value = QLabel("—")
        value.setObjectName("SummaryValue")
        layout.addWidget(label)
        layout.addWidget(value)
        return value

    def _summary_sep(self, layout: QHBoxLayout) -> None:
        sep = QLabel("|")
        sep.setObjectName("SummarySep")
        layout.addWidget(sep)

    def _icon_button(self, layout: QHBoxLayout, glyph: str, tooltip: str, callback) -> None:
        button = theme.make_button(glyph, "text")
        button.setObjectName("IconButton")
        button.setToolTip(tooltip)
        button.setFixedSize(24, 22)
        button.clicked.connect(lambda _=False: callback())
        layout.addWidget(button)

    # ---------------- data ----------------
    def _project_images(self) -> List[Path]:
        project = self.state.current_project
        if not project:
            return []
        found: Dict[str, Path] = {}
        for folder in (project.work_dir, project.input_dir, project.output_dir):
            if not folder.exists():
                continue
            try:
                for image in sorted(folder.rglob("*.img")):
                    found.setdefault(image.name.lower(), image)
                    if len(found) >= 64:
                        break
            except Exception:
                continue
        return list(found.values())

    def _output_label(self) -> str:
        project = self.state.current_project
        if project is None:
            return "projects/…/output/"
        return f"projects/{project.name}/output/"

    def _extracted_dir(self, name: str) -> Optional[Path]:
        project = self.state.current_project
        if project is None:
            return None
        return project.work_dir / "extracted" / name

    def _status_for(self, name: str, image: Path) -> Tuple[str, str]:
        """Return (status text, colour)."""
        folder = self._extracted_dir(name)
        if folder is None or not folder.exists():
            return "Não extraído", theme.MUTED
        try:
            newest = max(
                (item.stat().st_mtime for item in folder.rglob("*") if item.is_file()),
                default=0,
            )
            if newest > image.stat().st_mtime:
                return "Modificado", theme.WARNING
        except Exception:
            pass
        return "Pronto", theme.SUCCESS

    def _fs_for(self, name: str, image: Path) -> str:
        if name.lower() in BOOT_NAMES:
            return "IMG"
        try:
            detected = (self.state.partitions.detect_fs(str(image)) or "?").upper()
        except Exception:
            detected = "?"
        if detected in ("?", "UNKNOWN", "RAW", ""):
            return "IMG"
        return detected

    # ---------------- refresh ----------------
    def refresh(self) -> None:
        project = self.state.current_project
        images = self._project_images()
        total_size = 0
        self.table.setRowCount(0)
        for image in images:
            try:
                size = image.stat().st_size
            except Exception:
                size = 0
            total_size += size
            name = image.stem
            fs = self._fs_for(name, image)
            status, status_color = self._status_for(name, image)

            row = self.table.rowCount()
            self.table.insertRow(row)
            name_item = table_item(name, theme.ON_SURFACE)
            font = QFont(name_item.font())
            font.setBold(True)
            name_item.setFont(font)
            self.table.setItem(row, 0, name_item)
            self.table.setCellWidget(row, 1, FsBadge(fs))
            size_item = table_item(human_size(size, 2), theme.MUTED)
            size_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(row, 2, size_item)
            self.table.setItem(row, 3, table_item(status, status_color))
            self.table.setCellWidget(row, 4, self._actions(name, str(image), fs))

        self.total_value.setText(human_size(total_size, 2))
        self.active_value.setText(str(len(images)))
        self.output_value.setText(self._output_label())
        self.progress_bar.setValue(int(max(0.0, min(1.0, self.state.progress)) * 100))

    def _actions(self, name: str, path: str, fs: str) -> QWidget:
        if name.lower() in BOOT_NAMES:
            go_boot = lambda: self.navigate_requested.emit("boot")  # noqa: E731
            return action_row(
                [
                    ("Unpack", go_boot, ""),
                    ("Patch AVB", go_boot, ""),
                    ("Repack", go_boot, "accent"),
                ]
            )
        return action_row(
            [
                ("Extrair", lambda: self._extract_partition(name, path, fs), ""),
                ("Repack", lambda: self._repack_partition(name, fs), "accent"),
                ("Mount", lambda: self._mount_partition(name), ""),
            ]
        )

    # ---------------- actions ----------------
    def _extract_partition(self, name: str, path: str, fs: str = "") -> None:
        project = self.state.current_project
        if project is None:
            self.state.toast(self.t("dashboard.no_projects"))
            return
        out_dir = project.work_dir / "extracted" / name
        self.state.set_status(self.t("dashboard.partition_extracting"))
        self.state.set_progress(0.1)
        detected = fs.lower() if fs.lower() in ("erofs", "ext4", "f2fs") else None

        def done(result, error):
            self.state.set_progress(0.0 if error else 1.0)
            if error:
                self.state.log(f"[ERRO] {name}: {error}", logging.ERROR)
                self.state.toast(str(error))
            else:
                self.state.log(f"[OK] {self.t('dashboard.action.extracted')}: {name}", logging.INFO)
                self.state.toast(f"{self.t('dashboard.action.extracted')}: {name}")
            self.refresh()

        self.run_bg(
            self.state.partitions.extract_partition,
            path,
            str(out_dir),
            fs=detected,
            done=done,
        )

    def _repack_partition(self, name: str, fs: str) -> None:
        project = self.state.current_project
        source = self._extracted_dir(name)
        if project is None or source is None or not source.exists():
            self.state.toast("Extraia a partição antes de reempacotar.")
            return
        suggested = str(project.output_dir / f"{name}.new.img")
        output, _ = QFileDialog.getSaveFileName(
            self,
            self.t("partitions.repack"),
            suggested,
            "Images (*.img);;All files (*)",
        )
        if not output:
            return
        fs_key = fs.lower() if fs.lower() in ("erofs", "ext4", "f2fs") else "erofs"
        self.state.set_status(self.t("partitions.repacking"))

        def done(result, error):
            if error:
                self.state.toast(str(error))
                self.state.log(f"[ERRO] {name}: {error}", logging.ERROR)
                return
            self.state.toast(f"{self.t('partitions.repack_done')}: {name}")
            self.state.set_status(self.t("partitions.repack_done"))
            self.refresh()

        self.run_bg(
            self.state.partitions.repack_partition,
            str(source),
            output,
            fs=fs_key,
            label=name,
            done=done,
        )

    def _mount_partition(self, name: str) -> None:
        folder = self._extracted_dir(name)
        if folder is None or not folder.exists():
            self.state.toast("Extraia a partição antes de abrir.")
            return
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
        self.state.log(f"[OK] {name}: {folder}", logging.INFO)

    def _clear_partition(self, name: str) -> None:
        project = self.state.current_project
        if project is None:
            self.state.toast(self.t("dashboard.no_projects"))
            return
        target = project.work_dir / "extracted" / name
        try:
            base = (project.work_dir / "extracted").resolve()
            resolved = target.resolve()
            if resolved != base and base not in resolved.parents:
                raise ValueError("Invalid extraction path")
            if target.exists():
                shutil.rmtree(target)
            self.state.log(f"[OK] {self.t('dashboard.action.cleared')}: {name}", logging.INFO)
            self.state.toast(f"{self.t('dashboard.action.cleared')}: {name}")
            self.refresh()
        except Exception as exc:
            self.state.log(str(exc), logging.ERROR)
            self.state.toast(str(exc))

    def _load_firmware(self) -> None:
        project = self.state.current_project
        if project is None:
            self.state.toast(self.t("dashboard.no_projects"))
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            self.t("modern.load_firmware"),
            "",
            "Firmware (*.zip *.tar *.tar.md5 *.ozip *.bin *.img);;All files (*)",
        )
        if not path:
            return

        def done(result, error):
            if error:
                self.state.toast(str(error))
                return
            self.state.toast(f"{self.t('dashboard.imported')}: {Path(str(result)).name}")
            self.refresh()

        self.run_bg(self.state.project_manager.import_input, project.name, path, done=done)

    def _start_process(self) -> None:
        project = self.state.current_project
        if project is None:
            self.state.toast(self.t("dashboard.no_projects"))
            return
        images = [str(p) for p in self._project_images()]
        if not images:
            self.state.toast(self.t("dashboard.action.select_input"))
            return
        output = str(project.output_dir / "IkarioROM-flashable.zip")
        self.state.set_status(self.t("dashboard.kitchen_starting"))
        self.state.set_progress(0.1)

        def done(result, error):
            self.state.set_progress(0.0 if error else 1.0)
            if error:
                self.state.set_status(self.t("dashboard.kitchen_failed"))
                self.state.toast(str(error))
            else:
                self.state.set_status(self.t("dashboard.kitchen_done"))
                self.state.toast(f"{self.t('dashboard.kitchen_done')}: {result.get('output', output)}")

        self.run_bg(self.state.builder.build_flashable_zip, output, images, done=done)

    def _save_project(self) -> None:
        project = self.state.current_project
        if project is None:
            return
        try:
            self.state.project_manager.save_project(project)
            self.state.toast(self.t("modern.save_project"))
        except Exception as exc:
            self.state.toast(str(exc))

    def _clean_project(self) -> None:
        project = self.state.current_project
        if project is None:
            self.state.toast(self.t("dashboard.no_projects"))
            return
        try:
            self.state.clean_project(project.name, keep_input=True)
            self.state.toast(self.t("dashboard.cleaned"))
            self.refresh()
        except Exception as exc:
            self.state.toast(str(exc))

    # ---------------- state hooks ----------------
    def _on_progress(self, value: float) -> None:
        self.progress_bar.setValue(int(max(0.0, min(1.0, value)) * 100))

    def on_show(self) -> None:
        self.refresh()

    def on_project_changed(self) -> None:
        self.refresh()

    def dispose(self) -> None:
        for signal, slot in (
            (self.state.projects_changed, self.refresh),
            (self.state.progress_changed, self._on_progress),
        ):
            try:
                signal.disconnect(slot)
            except Exception:
                pass
        super().dispose()
