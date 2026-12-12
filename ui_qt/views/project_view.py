"""Project workspace: extractor, partition tools, super manager and file explorer."""
from __future__ import annotations

import logging
import shutil
from pathlib import Path
from typing import Dict, List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFileSystemModel,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPlainTextEdit,
    QTabWidget,
    QTreeView,
    QVBoxLayout,
    QWidget,
)

from .. import theme
from ..cyber_widgets import CircularHudGauge, SuperMatrixVisualizer
from ..widgets import (
    Card,
    SectionHeader,
    data_table,
    hint,
    human_size,
    muted,
    path_row,
    read_only_text,
    table_item,
)
from .base_view import BaseView


def _mapping(text: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for line in (text or "").splitlines():
        if "=" not in line:
            continue
        name, path = line.split("=", 1)
        if name.strip() and path.strip():
            out[name.strip()] = path.strip()
    return out


class ProjectView(BaseView):
    view_key = "project"

    def __init__(self, state, parent: Optional[QWidget] = None):
        super().__init__(state, parent)
        self._super_info: Dict[str, object] = {}
        self._build()
        self._apply_project_defaults()

    # ---------------- shell ----------------
    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_extractor_tab(), self.t("extractor.title"))
        self.tabs.addTab(self._build_partitions_tab(), self.t("partitions.title"))
        self.tabs.addTab(self._build_super_tab(), self.t("super.title"))
        self.tabs.addTab(self._build_explorer_tab(), self.t("files.title"))
        layout.addWidget(self.tabs)

    def select_tab(self, index: int) -> None:
        if 0 <= index < self.tabs.count():
            self.tabs.setCurrentIndex(index)

    # =================================================================
    # Extractor
    # =================================================================
    def _build_extractor_tab(self) -> QWidget:
        t = self.t
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        card = Card()
        card.add(SectionHeader(t("extractor.title"), t("extractor.selection"), glyph="⇩"))
        self.extract_source = QLineEdit()
        self.extract_source.setPlaceholderText(t("extractor.source"))
        card.add(path_row(self.extract_source, lambda: self.browse_file(self.extract_source)))
        self.extract_output = QLineEdit()
        self.extract_output.setPlaceholderText(t("extractor.output"))
        card.add(path_row(self.extract_output, lambda: self.browse_dir(self.extract_output)))

        detect_row = QHBoxLayout()
        self.extract_detected = muted(f"{t('extractor.detected')}: -")
        detect_row.addWidget(self.extract_detected, 1)
        detect_button = theme.make_button(t("extractor.detect"), "outlined", "⌕")
        detect_button.clicked.connect(self._detect_input)
        detect_row.addWidget(detect_button)
        card.add_layout(detect_row)

        buttons = QHBoxLayout()
        extract_button = theme.make_button(t("extractor.extract"), "filled", "▶")
        extract_button.clicked.connect(self._extract_input)
        import_button = theme.make_button(t("extractor.import_input"), "tonal", "⇧")
        import_button.clicked.connect(self._import_input)
        buttons.addWidget(extract_button)
        buttons.addWidget(import_button)
        buttons.addStretch(1)
        card.add_layout(buttons)

        self.extract_result = read_only_text(100)
        card.add(self.extract_result)
        layout.addWidget(card)

        supported = Card()
        supported.add(SectionHeader(t("extractor.supported"), glyph="◇"))
        supported.add(hint(t("extractor.supported_hint")))
        layout.addWidget(supported)
        layout.addStretch(1)
        return page

    def _detect_input(self) -> None:
        source = self.extract_source.text().strip()
        if not source:
            self.state.toast(self.t("extractor.source_required"))
            return
        try:
            kind = self.state.extractor.detect_type(Path(source))
            self.extract_detected.setText(f"{self.t('extractor.detected')}: {kind}")
        except Exception as exc:
            self.extract_detected.setText(str(exc))

    def _extract_input(self) -> None:
        source = self.extract_source.text().strip()
        output = self.extract_output.text().strip()
        if not source:
            self.state.toast(self.t("extractor.source_required"))
            return
        if not output:
            self.state.toast(self.t("extractor.output_required"))
            return
        self.state.set_status(self.t("extractor.working"))
        self.state.set_progress(0.1)

        def done(result, error):
            self.state.set_progress(0.0 if error else 1.0)
            if error:
                self.state.set_status(self.t("extractor.failed"))
                self.state.toast(str(error))
                self.extract_result.setPlainText(str(error))
                return
            text = f"{self.t('extractor.extraction_done')}: {result.get('output', output)}"
            self.extract_result.setPlainText(text)
            self.state.set_status(self.t("extractor.extraction_done"))
            self.state.toast(self.t("extractor.extraction_done"))

        self.run_bg(self.state.extractor.extract, source, output, done=done)

    def _import_input(self) -> None:
        source = self.extract_source.text().strip()
        project = self.state.current_project
        if not source:
            self.state.toast(self.t("extractor.source_required"))
            return
        if project is None:
            self.state.toast(self.t("dashboard.no_projects"))
            return

        def done(result, error):
            if error:
                self.state.toast(str(error))
            else:
                self.state.toast(f"{self.t('dashboard.imported')}: {Path(str(result)).name}")

        self.run_bg(self.state.project_manager.import_input, project.name, source, done=done)

    # =================================================================
    # Partitions
    # =================================================================
    def _build_partitions_tab(self) -> QWidget:
        t = self.t
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        extract_card = Card()
        extract_card.add(SectionHeader(t("partitions.extract"), glyph="▦"))
        self.part_image = QLineEdit()
        self.part_image.setPlaceholderText(t("partitions.image"))
        extract_card.add(path_row(self.part_image, self._browse_partition_image))
        self.part_out_dir = QLineEdit()
        self.part_out_dir.setPlaceholderText(t("partitions.output_dir"))
        extract_card.add(path_row(self.part_out_dir, lambda: self.browse_dir(self.part_out_dir)))
        extract_row = QHBoxLayout()
        self.part_fs = QComboBox()
        self.part_fs.addItems(["auto", "erofs", "ext4", "f2fs"])
        extract_row.addWidget(QLabel(t("partitions.fs")))
        extract_row.addWidget(self.part_fs)
        extract_button = theme.make_button(t("partitions.extract"), "filled", "⇩")
        extract_button.clicked.connect(self._extract_partition)
        extract_row.addWidget(extract_button)
        extract_row.addStretch(1)
        extract_card.add_layout(extract_row)
        layout.addWidget(extract_card)

        repack_card = Card()
        repack_card.add(SectionHeader(t("partitions.repack"), glyph="⇧"))
        self.repack_source = QLineEdit()
        self.repack_source.setPlaceholderText(t("partitions.source_dir"))
        repack_card.add(path_row(self.repack_source, lambda: self.browse_dir(self.repack_source)))
        self.repack_output = QLineEdit()
        self.repack_output.setPlaceholderText(t("partitions.output_image"))
        repack_card.add(path_row(self.repack_output, lambda: self.save_file(self.repack_output)))
        repack_row = QHBoxLayout()
        self.repack_fs = QComboBox()
        self.repack_fs.addItems(["erofs", "ext4", "f2fs"])
        self.repack_label = QLineEdit()
        self.repack_label.setPlaceholderText(t("build.label"))
        repack_row.addWidget(QLabel(t("partitions.fs")))
        repack_row.addWidget(self.repack_fs)
        repack_row.addWidget(self.repack_label, 1)
        repack_button = theme.make_button(t("partitions.repack"), "tonal", "⚙")
        repack_button.clicked.connect(self._repack_partition)
        repack_row.addWidget(repack_button)
        repack_card.add_layout(repack_row)
        self.part_status = muted("")
        repack_card.add(self.part_status)
        layout.addWidget(repack_card)
        layout.addStretch(1)
        return page

    def _browse_partition_image(self) -> None:
        path = self.browse_file(self.part_image)
        if not path:
            return
        try:
            fs = self.state.partitions.detect_fs(path)
            index = self.part_fs.findText(fs)
            if index >= 0:
                self.part_fs.setCurrentIndex(index)
            self.part_status.setText(f"{self.t('partitions.fs')}: {fs}")
        except Exception as exc:
            self.part_status.setText(str(exc))

    def _extract_partition(self) -> None:
        image = self.part_image.text().strip()
        out_dir = self.part_out_dir.text().strip()
        if not image or not out_dir:
            self.state.toast(self.t("partitions.required"))
            return
        fs = self.part_fs.currentText()
        self.state.set_status(self.t("partitions.extracting"))
        self.state.set_progress(0.1)

        def done(result, error):
            self.state.set_progress(0.0 if error else 1.0)
            if error:
                self.part_status.setText(str(error))
                self.state.toast(str(error))
                return
            self.part_status.setText(f"{self.t('partitions.extract_done')}: {result.get('output', out_dir)}")
            self.state.set_status(self.t("partitions.extract_done"))
            self.state.toast(self.t("partitions.extract_done"))

        self.run_bg(
            self.state.partitions.extract_partition,
            image,
            out_dir,
            fs=None if fs == "auto" else fs,
            done=done,
        )

    def _repack_partition(self) -> None:
        source = self.repack_source.text().strip()
        output = self.repack_output.text().strip()
        if not source or not output:
            self.state.toast(self.t("partitions.required_repack"))
            return
        fs = self.repack_fs.currentText()
        label = self.repack_label.text().strip() or Path(source).name
        self.state.set_status(self.t("partitions.repacking"))

        def done(result, error):
            if error:
                self.part_status.setText(str(error))
                self.state.toast(str(error))
                return
            self.part_status.setText(f"{self.t('partitions.repack_done')}: {result.get('output', output)}")
            self.state.set_status(self.t("partitions.repack_done"))
            self.state.toast(self.t("partitions.repack_done"))

        self.run_bg(self.state.partitions.repack_partition, source, output, fs=fs, label=label, done=done)

    # =================================================================
    # Super
    # =================================================================
    def _build_super_tab(self) -> QWidget:
        t = self.t
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        inspect_card = Card()
        inspect_card.add(SectionHeader(t("super.inspect"), glyph="◎"))
        self.super_image = QLineEdit()
        self.super_image.setPlaceholderText(t("super.image"))
        inspect_card.add(path_row(self.super_image, lambda: self.browse_file(self.super_image)))
        buttons = QHBoxLayout()
        inspect_button = theme.make_button(t("super.inspect"), "filled", "⌕")
        inspect_button.clicked.connect(self._inspect_super)
        extract_button = theme.make_button(t("super.extract_images"), "tonal", "⇩")
        extract_button.clicked.connect(self._extract_super)
        buttons.addWidget(inspect_button)
        buttons.addWidget(extract_button)
        buttons.addStretch(1)
        inspect_card.add_layout(buttons)
        self.super_info = muted(t("super.hint"))
        inspect_card.add(self.super_info)
        self.super_groups = muted("")
        inspect_card.add(self.super_groups)
        self.super_table = data_table([t("super.partition"), t("super.group_col"), t("super.size"), t("super.readonly")])
        self.super_table.setMinimumHeight(180)
        inspect_card.add(self.super_table)
        self.super_gauge = CircularHudGauge("SUPER CAPACITY", "—", "0%", 0, "#00F0FF")
        inspect_card.add(self.super_gauge)
        self.super_matrix = SuperMatrixVisualizer(title=t("super.matrix_title"))
        inspect_card.add(self.super_matrix)
        layout.addWidget(inspect_card)

        images_card = Card()
        images_card.add(SectionHeader(t("super.extracted_images"), glyph="▤"))
        self.super_out_dir = QLineEdit()
        self.super_out_dir.setPlaceholderText(t("super.extract_output"))
        images_card.add(path_row(self.super_out_dir, lambda: self.browse_dir(self.super_out_dir)))
        self.super_images_list = QListWidget()
        self.super_images_list.setMinimumHeight(140)
        images_card.add(self.super_images_list)
        self.super_result = muted("")
        images_card.add(self.super_result)
        layout.addWidget(images_card)

        repack_card = Card()
        repack_card.add(SectionHeader(t("super.repack"), glyph="⚙"))
        size_row = QHBoxLayout()
        self.super_device_size = QLineEdit()
        self.super_device_size.setPlaceholderText(t("super.device_size"))
        self.super_group = QLineEdit("main")
        self.super_group.setPlaceholderText(t("super.group"))
        size_row.addWidget(self.super_device_size, 2)
        size_row.addWidget(self.super_group, 1)
        repack_card.add_layout(size_row)
        self.super_out_img = QLineEdit()
        self.super_out_img.setPlaceholderText(t("super.output"))
        repack_card.add(path_row(self.super_out_img, lambda: self.save_file(self.super_out_img)))
        self.super_manual = QPlainTextEdit()
        self.super_manual.setPlaceholderText(t("super.part_images"))
        self.super_manual.setMaximumHeight(90)
        repack_card.add(self.super_manual)
        repack_button = theme.make_button(t("super.repack_now"), "filled", "⚙")
        repack_button.clicked.connect(self._repack_super)
        repack_card.add(repack_button)
        layout.addWidget(repack_card)
        layout.addStretch(1)
        return page

    def _inspect_super(self) -> None:
        image = self.super_image.text().strip()
        if not image:
            self.state.toast(self.t("super.required"))
            return
        self.state.set_status(self.t("super.inspecting"))
        self.state.set_progress(0.2)

        def done(result, error):
            self.state.set_progress(0.0 if error else 1.0)
            if error:
                self.state.toast(str(error))
                self.state.log(f"[ERRO] {error}", logging.ERROR)
                return
            self._super_info = dict(result or {})
            self.super_table.setRowCount(0)
            for part in result.get("partitions", []):
                size = part.get("size") or 0
                row = self.super_table.rowCount()
                self.super_table.insertRow(row)
                self.super_table.setItem(row, 0, table_item(part.get("name", "")))
                self.super_table.setItem(row, 1, table_item(part.get("group", "")))
                self.super_table.setItem(row, 2, table_item(f"{size} ({int(size) / 1024 / 1024:.1f} MB)" if size else "-"))
                self.super_table.setItem(row, 3, table_item(part.get("readonly", "")))
            groups = result.get("groups", [])
            self.super_groups.setText(
                "\n".join(f"{g.get('name')}: max={g.get('maximum_size')} flags={g.get('flags')}" for g in groups)
                or self.t("super.no_groups")
            )
            if groups and groups[0].get("name"):
                self.super_group.setText(str(groups[0]["name"]))
            size = result.get("size") or 0
            if size:
                self.super_device_size.setText(str(size))
            self.super_info.setText(
                f"{self.t('super.image')}: {result.get('image', '')} | {self.t('super.size')}: {size}"
                f" | {self.t('super.used')}: {result.get('used', 0)} | {self.t('super.free')}: {result.get('free_estimate', '')}"
            )
            # Matriz visual + gauge alimentados pelo lpdump real.
            parts = [
                (str(p.get("name") or ""), int(p.get("size") or 0))
                for p in result.get("partitions", [])
            ]
            total = int(size or 0) or None
            used = sum(s for _n, s in parts)
            self.super_matrix.set_data(parts, total)
            pct = int(used * 100 / total) if total else 0
            self.super_gauge.set_value(
                pct, f"{pct}%",
                f"{human_size(used)} / {human_size(total) if total else '?'}",
            )
            self.state.set_status(self.t("super.inspect_done"))

        self.run_bg(self.state.super_manager.inspect, image, done=done)

    def _extract_super(self) -> None:
        image = self.super_image.text().strip()
        out_dir = self.super_out_dir.text().strip()
        if not image:
            self.state.toast(self.t("super.required"))
            return
        if not out_dir:
            self.state.toast(self.t("super.extract_output_required"))
            return
        self.state.set_status(self.t("super.extracting_images"))
        self.state.set_progress(0.1)

        def done(result, error):
            self.state.set_progress(0.0 if error else 1.0)
            if error:
                self.state.toast(str(error))
                self.super_result.setText(str(error))
                return
            self.super_images_list.clear()
            folder = Path(out_dir)
            images = sorted(folder.rglob("*.img")) if folder.exists() else []
            for image_path in images:
                try:
                    size = image_path.stat().st_size
                except Exception:
                    size = 0
                item = QListWidgetItem(f"{image_path.name}  ({human_size(size)})")
                item.setData(Qt.ItemDataRole.UserRole, str(image_path))
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                item.setCheckState(Qt.CheckState.Checked)
                self.super_images_list.addItem(item)
            if not images:
                self.super_images_list.addItem(self.t("super.no_extracted"))
            self.super_result.setText(f"{self.t('super.extracted_done')}: {len(images)}")
            self.state.set_status(self.t("super.extracted_done"))

        self.run_bg(self.state.extractor.extract, image, out_dir, done=done)

    def _selected_super_images(self) -> List[Dict[str, object]]:
        parts: List[Dict[str, object]] = []
        group = self.super_group.text().strip() or "main"
        for index in range(self.super_images_list.count()):
            item = self.super_images_list.item(index)
            path = item.data(Qt.ItemDataRole.UserRole)
            if item.checkState() == Qt.CheckState.Checked and path:
                parts.append({"name": Path(str(path)).stem, "image": str(path), "group": group, "readonly": True})
        if not parts:
            for name, path in _mapping(self.super_manual.toPlainText()).items():
                parts.append({"name": name, "image": path, "group": group, "readonly": True})
        return parts

    def _repack_super(self) -> None:
        output = self.super_out_img.text().strip()
        if not output:
            self.state.toast(self.t("super.output_required"))
            return
        try:
            parts = self._selected_super_images()
        except Exception as exc:
            self.state.toast(str(exc))
            return
        if not parts:
            self.state.toast(self.t("super.select_images_first"))
            return
        try:
            size = int(self.super_device_size.text().strip() or self._super_info.get("size") or 0)
        except ValueError:
            size = 0
        if size <= 0:
            self.state.toast(self.t("super.device_size_required"))
            return
        group = self.super_group.text().strip() or "main"
        self.state.set_status(self.t("super.repacking"))
        self.state.set_progress(0.2)

        def done(result, error):
            self.state.set_progress(0.0 if error else 1.0)
            if error:
                self.state.toast(str(error))
                self.state.log(f"[ERRO] {error}", logging.ERROR)
                return
            self.state.toast(self.t("super.repack_done"))
            self.state.set_status(self.t("super.repack_done"))

        self.run_bg(
            self.state.super_manager.repack,
            output,
            device_size=size,
            groups={group: size},
            partitions=parts,
            done=done,
        )

    # =================================================================
    # Explorer
    # =================================================================
    def _build_explorer_tab(self) -> QWidget:
        t = self.t
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(6)

        card = Card()
        card.add(SectionHeader(t("files.title"), glyph="▤"))
        self.explorer_model = QFileSystemModel(self)
        self.explorer_model.setReadOnly(True)
        self.explorer = QTreeView()
        self.explorer.setModel(self.explorer_model)
        self.explorer.setAlternatingRowColors(True)
        self.explorer.setMinimumHeight(320)
        self.explorer.setColumnWidth(0, 280)
        self.explorer.doubleClicked.connect(self._explorer_open)
        card.add(self.explorer)

        buttons = QHBoxLayout()
        root_button = theme.make_button(t("files.project_root"), "tonal", "⌂")
        root_button.clicked.connect(self._explorer_project_root)
        up_button = theme.make_button(t("files.up"), "outlined", "↑")
        up_button.clicked.connect(self._explorer_up)
        extract_button = theme.make_button(t("files.extract_file"), "outlined", "⇩")
        extract_button.clicked.connect(self._explorer_extract)
        delete_button = theme.make_button(t("files.delete"), "error", "⌫")
        delete_button.clicked.connect(self._explorer_delete)
        for button in (root_button, up_button, extract_button, delete_button):
            buttons.addWidget(button)
        buttons.addStretch(1)
        card.add_layout(buttons)
        layout.addWidget(card)
        return page

    def _explorer_root(self) -> Path:
        project = self.state.current_project
        return project.dir if project else Path.cwd()

    def _set_explorer_root(self) -> None:
        root = self._explorer_root()
        index = self.explorer_model.setRootPath(str(root))
        self.explorer.setRootIndex(index)

    def _explorer_selected(self) -> Optional[Path]:
        index = self.explorer.currentIndex()
        if not index.isValid():
            return None
        return Path(self.explorer_model.filePath(index))

    def _explorer_open(self, index) -> None:
        path = Path(self.explorer_model.filePath(index))
        if path.is_dir():
            self.explorer.setRootIndex(index)

    def _explorer_project_root(self) -> None:
        self._set_explorer_root()

    def _explorer_up(self) -> None:
        current = self.explorer.rootIndex()
        parent = current.parent()
        if parent.isValid():
            self.explorer.setRootIndex(parent)

    def _explorer_extract(self) -> None:
        target = self._explorer_selected()
        if target is None or not target.exists():
            self.state.toast(self.t("files.select_item"))
            return
        destination = QFileDialog.getExistingDirectory(self, self.t("files.extract_file"), str(target.parent))
        if not destination:
            return
        try:
            dest = Path(destination) / target.name
            if target.is_dir():
                shutil.copytree(target, dest, dirs_exist_ok=True)
            else:
                shutil.copy2(target, dest)
            self.state.log(f"[OK] {self.t('files.extracted')}: {dest}", logging.INFO)
            self.state.toast(f"{self.t('files.extracted')}: {dest}")
        except Exception as exc:
            self.state.toast(str(exc))

    def _explorer_delete(self) -> None:
        target = self._explorer_selected()
        if target is None or not target.exists():
            self.state.toast(self.t("files.select_item"))
            return
        answer = QMessageBox.question(self, self.t("files.delete"), str(target))
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            if target.is_dir():
                shutil.rmtree(target)
            else:
                target.unlink()
            self.state.log(f"[OK] {self.t('files.deleted')}: {target}", logging.INFO)
            self.state.toast(self.t("files.deleted"))
        except Exception as exc:
            self.state.toast(str(exc))

    # =================================================================
    # Project defaults
    # =================================================================
    def _apply_project_defaults(self) -> None:
        project = self.state.current_project
        if project is None:
            return
        self.extract_output.setText(str(project.work_dir))
        if not self.extract_source.text().strip() and project.source_file:
            self.extract_source.setText(project.source_file)
        self.part_out_dir.setText(str(project.work_dir / "extracted"))
        self.super_out_dir.setText(str(project.work_dir / "super_extracted"))
        self.super_out_img.setText(str(project.output_dir / "super.new.img"))
        self._set_explorer_root()

    def on_show(self) -> None:
        self._apply_project_defaults()

    def on_project_changed(self) -> None:
        self._apply_project_defaults()
