"""Home dashboard: status cards, partition table and the extraction funnel."""
from __future__ import annotations

import logging
import shutil
from pathlib import Path
from typing import Dict, List, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.config import get_platform_key
from core.props import read_build_prop

from .. import theme
from ..widgets import (
    Card,
    MetricCard,
    SectionHeader,
    StatusBadge,
    data_table,
    hint,
    human_size,
    muted,
    table_item,
    wrap_scroll,
)
from .base_view import BaseView

NA = "N/A"


class DashboardView(BaseView):
    view_key = "dashboard"
    navigate_requested = Signal(str)

    def __init__(self, state, parent: Optional[QWidget] = None):
        super().__init__(state, parent)
        self._build()
        self.state.projects_changed.connect(self.refresh)
        self.state.progress_changed.connect(self._on_progress)
        self.state.status_changed.connect(self._on_status)
        self.refresh()

    # ---------------- construction ----------------
    def _build(self) -> None:
        t = self.t
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        content = QWidget()
        layout = QVBoxLayout(content)
        layout.setContentsMargins(18, 16, 18, 18)
        layout.setSpacing(14)

        layout.addWidget(SectionHeader(t("nav.dashboard"), t("dashboard.summary"), glyph="⌂", big=True))

        grid = QGridLayout()
        grid.setSpacing(12)
        self.card_project = MetricCard(t("dashboard.current"), "—", "▤", theme.PRIMARY)
        self.card_partitions = MetricCard(t("dashboard.summary.partitions"), "0", "▦", theme.TERTIARY)
        self.card_platform = MetricCard(t("header.platform"), "—", "⚙", theme.SECONDARY)
        self.card_free = MetricCard(t("dashboard.free_space"), "—", "◲", theme.SUCCESS)
        for column, card in enumerate((self.card_project, self.card_partitions, self.card_platform, self.card_free)):
            grid.addWidget(card, 0, column)
        layout.addLayout(grid)

        table_card = Card()
        head = QHBoxLayout()
        head.addWidget(SectionHeader(t("dashboard.partition_table"), glyph="▦"), 1)
        self.partition_count = StatusBadge("0", theme.MUTED)
        head.addWidget(self.partition_count)
        refresh_button = theme.make_button(t("common.refresh"), "outlined")
        refresh_button.clicked.connect(self.refresh)
        head.addWidget(refresh_button)
        table_card.add_layout(head)
        self.table = data_table(
            [
                t("dashboard.partition_name"),
                t("dashboard.partition_fs"),
                t("dashboard.partition_size"),
                t("dashboard.partition_status"),
                t("dashboard.partition_actions"),
            ]
        )
        self.table.setMinimumHeight(220)
        self.table.verticalHeader().setDefaultSectionSize(48)
        self.table.verticalHeader().setMinimumSectionSize(48)
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeMode.ResizeToContents)
        table_card.add(self.table)
        table_card.add(hint(t("dashboard.partition_hint")))
        layout.addWidget(table_card)

        progress_card = Card()
        progress_head = QHBoxLayout()
        progress_head.addWidget(QLabel(t("modern.progress")))
        self.progress_label = QLabel("0%")
        self.progress_label.setStyleSheet(f"color: {theme.PRIMARY}; font-weight: 700;")
        progress_head.addStretch(1)
        progress_head.addWidget(self.progress_label)
        progress_card.add_layout(progress_head)
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        progress_card.add(self.progress_bar)
        self.status_label = muted(self.state.status_text)
        progress_card.add(self.status_label)
        layout.addWidget(progress_card)

        actions = QHBoxLayout()
        actions.setSpacing(10)
        load_button = theme.make_button(t("modern.load_firmware"), "tonal", "⇧")
        load_button.clicked.connect(self._load_firmware)
        start_button = theme.make_button(t("modern.start_process"), "filled", "▶")
        start_button.clicked.connect(self._start_process)
        save_button = theme.make_button(t("modern.save_project"), "tonal", "✓")
        save_button.clicked.connect(self._save_project)
        clean_button = theme.make_button(t("common.clean"), "outlined", "⌫")
        clean_button.clicked.connect(self._clean_project)
        for button in (load_button, start_button, save_button, clean_button):
            actions.addWidget(button)
        actions.addStretch(1)
        layout.addLayout(actions)
        layout.addStretch(1)
        outer.addWidget(wrap_scroll(content))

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

    def _read_props(self) -> Dict[str, str]:
        project = self.state.current_project
        if not project:
            return {}
        for base in (project.work_dir, project.output_dir, project.input_dir):
            if not base.exists():
                continue
            try:
                found = next(base.rglob("build.prop"), None)
            except Exception:
                found = None
            if found:
                try:
                    return read_build_prop(found)
                except Exception:
                    return {}
        return {}

    # ---------------- refresh ----------------
    def refresh(self) -> None:
        project = self.state.current_project
        images = self._project_images()
        total_size = 0
        rows = []
        for image in images:
            try:
                size = image.stat().st_size
            except Exception:
                size = 0
            total_size += size
            try:
                fs = self.state.partitions.detect_fs(image).upper()
            except Exception:
                fs = "?"
            extracted = (project.work_dir / "extracted" / image.stem).exists() if project else False
            rows.append((image.stem, fs, human_size(size), extracted, str(image)))

        self.card_project.set_value(
            project.name if project else self.state.t("dashboard.no_projects_short"),
            str(project.dir) if project else self.state.t("dashboard.no_projects"),
        )
        self.card_partitions.set_value(str(len(images)), human_size(total_size))
        ok, total = self.state.binary_counts()
        self.card_platform.set_value(get_platform_key(), f"{ok}/{total} {self.state.t('header.binaries')}")
        try:
            usage = shutil.disk_usage(str(project.dir) if project else str(Path.home()))
            self.card_free.set_value(human_size(usage.free), human_size(usage.total))
        except Exception:
            self.card_free.set_value("—")

        self.table.setRowCount(0)
        for name, fs, size, extracted, path in rows:
            row = self.table.rowCount()
            self.table.insertRow(row)
            self.table.setItem(row, 0, table_item(name, theme.ON_SURFACE))
            self.table.setItem(row, 1, table_item(fs, theme.MUTED))
            self.table.setItem(row, 2, table_item(size, theme.MUTED))
            self.table.setItem(row, 3, table_item(self.state.t("dashboard.partition_extracted") if extracted else self.state.t("dashboard.partition_detected"), theme.SUCCESS if extracted else theme.PRIMARY))
            self.table.setCellWidget(row, 4, self._actions(name, path, fs if fs not in ("?", "UNKNOWN") else ""))
        self.partition_count.set_status(str(len(rows)), theme.PRIMARY if rows else theme.MUTED)
        self._on_progress(self.state.progress)

    def _actions(self, name: str, path: str, fs: str) -> QWidget:
        holder = QWidget()
        layout = QHBoxLayout(holder)
        layout.setContentsMargins(4, 2, 4, 2)
        layout.setSpacing(4)
        for label, callback, danger in (
            (self.t("dashboard.action.extract"), lambda: self._extract_partition(name, path, fs), False),
            (self.t("dashboard.action.edit"), lambda: self.navigate_requested.emit("project"), False),
            (self.t("dashboard.action.clear"), lambda: self._clear_partition(name), True),
        ):
            button = theme.make_button(label, "text")
            button.setMinimumHeight(30)
            if danger:
                button.setStyleSheet(f"color: {theme.ERROR};")
            button.clicked.connect(lambda _=False, cb=callback: cb())
            layout.addWidget(button)
        return holder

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
        percent = int(max(0.0, min(1.0, value)) * 100)
        self.progress_bar.setValue(percent)
        self.progress_label.setText(f"{percent}%")

    def _on_status(self, text: str) -> None:
        self.status_label.setText(text)

    def on_show(self) -> None:
        self.refresh()

    def on_project_changed(self) -> None:
        self.refresh()

    def dispose(self) -> None:
        for signal, slot in (
            (self.state.projects_changed, self.refresh),
            (self.state.progress_changed, self._on_progress),
            (self.state.status_changed, self._on_status),
        ):
            try:
                signal.disconnect(slot)
            except Exception:
                pass
        super().dispose()
