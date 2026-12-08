"""Build workspace: flashable packages, partition images, super and boot tools."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Optional

from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QPlainTextEdit,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .. import theme
from ..widgets import Card, SectionHeader, hint, human_size, muted, path_row, read_only_text
from .base_view import BaseView


def _lines(edit: QPlainTextEdit) -> List[str]:
    return [line.strip() for line in edit.toPlainText().splitlines() if line.strip()]


def _mapping(edit: QPlainTextEdit) -> dict[str, str]:
    out: dict[str, str] = {}
    for line in edit.toPlainText().splitlines():
        if "=" not in line:
            continue
        name, path = line.split("=", 1)
        if name.strip() and path.strip():
            out[name.strip()] = path.strip()
    return out


class CompileView(BaseView):
    view_key = "compile"

    def __init__(self, state, parent: Optional[QWidget] = None):
        super().__init__(state, parent)
        self._build()
        self._apply_project_defaults()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_build_tab(), self.t("nav.build"))
        self.tabs.addTab(self._build_boot_tab(), self.t("nav.boot"))
        layout.addWidget(self.tabs)

    # =================================================================
    # Build
    # =================================================================
    def _build_build_tab(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        self.build_tabs = QTabWidget()
        self.build_tabs.addTab(self._build_zip_page(), self.t("build.mode_package"))
        self.build_tabs.addTab(self._build_tar_page(), "TAR Odin")
        self.build_tabs.addTab(self._build_image_page(), self.t("build.mode_image"))
        self.build_tabs.addTab(self._build_super_page(), self.t("build.mode_super"))
        layout.addWidget(self.build_tabs)
        return page

    def _build_zip_page(self) -> QWidget:
        t = self.t
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        card = Card()
        card.add(SectionHeader(t("build.flashable"), glyph="▣"))
        self.zip_images = QPlainTextEdit()
        self.zip_images.setPlaceholderText(t("build.images"))
        self.zip_images.setMaximumHeight(130)
        card.add(self.zip_images)
        fill = theme.make_button(t("common.refresh"), "text", "↻")
        fill.clicked.connect(self._fill_images)
        card.add(fill)
        self.zip_output = QLineEdit()
        self.zip_output.setPlaceholderText(t("build.output_zip"))
        card.add(path_row(self.zip_output, lambda: self.save_file(self.zip_output, file_filter="ZIP (*.zip);;All files (*)")))
        build = theme.make_button(t("build.build_zip"), "filled", "▶")
        build.clicked.connect(self._build_zip)
        card.add(build)
        card.add(hint(t("build.zip_hint")))
        layout.addWidget(card)
        layout.addStretch(1)
        return page

    def _build_tar_page(self) -> QWidget:
        t = self.t
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        card = Card()
        card.add(SectionHeader("TAR Odin", glyph="▤"))
        self.tar_files = QPlainTextEdit()
        self.tar_files.setPlaceholderText(t("build.images"))
        self.tar_files.setMaximumHeight(150)
        card.add(self.tar_files)
        self.tar_output = QLineEdit()
        self.tar_output.setPlaceholderText(t("build.output_tar"))
        card.add(path_row(self.tar_output, lambda: self.save_file(self.tar_output, file_filter="TAR (*.tar);;All files (*)")))
        build = theme.make_button(t("build.build_tar"), "filled", "▶")
        build.clicked.connect(self._build_tar)
        card.add(build)
        self.tar_status = muted("")
        card.add(self.tar_status)
        layout.addWidget(card)
        layout.addStretch(1)
        return page

    def _build_image_page(self) -> QWidget:
        t = self.t
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        card = Card()
        card.add(SectionHeader(t("build.partition_section"), glyph="◫"))
        self.image_source = QLineEdit()
        self.image_source.setPlaceholderText(t("build.partition_source"))
        card.add(path_row(self.image_source, lambda: self.browse_dir(self.image_source)))
        row = QHBoxLayout()
        self.image_fs = QComboBox()
        self.image_fs.addItems(["erofs", "ext4", "f2fs"])
        self.image_label = QLineEdit("system")
        self.image_label.setPlaceholderText(t("build.label"))
        row.addWidget(QLabel(t("build.fs")))
        row.addWidget(self.image_fs)
        row.addWidget(self.image_label, 1)
        card.add_layout(row)
        self.image_output = QLineEdit()
        self.image_output.setPlaceholderText(t("build.partition_image"))
        card.add(path_row(self.image_output, lambda: self.save_file(self.image_output, file_filter="Images (*.img);;All files (*)")))
        build = theme.make_button(t("build.build_partition"), "filled", "⚙")
        build.clicked.connect(self._build_image)
        card.add(build)
        self.image_status = muted("")
        card.add(self.image_status)
        layout.addWidget(card)
        layout.addStretch(1)
        return page

    def _build_super_page(self) -> QWidget:
        t = self.t
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        card = Card()
        card.add(SectionHeader(t("build.super_section"), glyph="▦"))
        self.super_images = QPlainTextEdit()
        self.super_images.setPlaceholderText(t("build.super_images"))
        self.super_images.setMaximumHeight(130)
        card.add(self.super_images)
        self.super_output = QLineEdit()
        self.super_output.setPlaceholderText(t("build.super_output"))
        card.add(path_row(self.super_output, lambda: self.save_file(self.super_output, file_filter="Images (*.img);;All files (*)")))
        build = theme.make_button(t("build.build_super"), "filled", "▶")
        build.clicked.connect(self._build_super)
        card.add(build)
        self.super_status = muted("")
        card.add(self.super_status)
        layout.addWidget(card)
        layout.addStretch(1)
        return page

    # ---------------- build actions ----------------
    def _fill_images(self) -> None:
        project = self.state.current_project
        if project is None:
            self.state.toast(self.t("dashboard.no_projects"))
            return
        images: List[str] = []
        for folder in (project.work_dir, project.output_dir):
            if folder.exists():
                images.extend(str(p) for p in sorted(folder.rglob("*.img"))[:64])
        self.zip_images.setPlainText("\n".join(dict.fromkeys(images)))
        if not images:
            self.state.toast(self.t("modern.no_images"))

    def _build_zip(self) -> None:
        images = _lines(self.zip_images)
        output = self.zip_output.text().strip()
        if not images:
            self.state.toast(self.t("build.images_required"))
            return
        if not output:
            self.state.toast(self.t("build.partition_required"))
            return
        self.state.set_status(self.t("build.building_zip"))
        self.state.set_progress(0.1)

        def done(result, error):
            self.state.set_progress(0.0 if error else 1.0)
            if self.report_done(error, self.t("build.zip_done")):
                self.state.toast(f"{self.t('build.zip_done')}: {result.get('output', output)}")

        self.run_bg(self.state.builder.build_flashable_zip, output, images, done=done)

    def _build_tar(self) -> None:
        files = _lines(self.tar_files)
        output = self.tar_output.text().strip()
        if not files:
            self.state.toast(self.t("build.images_required"))
            return
        if not output:
            self.state.toast(self.t("build.partition_required"))
            return
        self.state.set_status(self.t("build.building_tar"))

        def done(result, error):
            if self.report_done(error, self.t("build.tar_done")):
                self.tar_status.setText(f"{self.t('build.tar_done')}: {result.get('output', output)}")

        self.run_bg(self.state.builder.build_tar, output, files, done=done)

    def _build_image(self) -> None:
        source = self.image_source.text().strip()
        output = self.image_output.text().strip()
        if not source or not output:
            self.state.toast(self.t("build.partition_required"))
            return
        self.state.set_status(self.t("build.building_partition"))

        def done(result, error):
            if self.report_done(error, self.t("build.partition_done")):
                self.image_status.setText(f"{self.t('build.partition_done')}: {result.get('output', output)}")

        self.run_bg(
            self.state.builder.build_partition_image,
            source,
            output,
            fs=self.image_fs.currentText(),
            label=self.image_label.text().strip(),
            done=done,
        )

    def _build_super(self) -> None:
        mapping = _mapping(self.super_images)
        output = self.super_output.text().strip()
        if not mapping:
            self.state.toast(self.t("build.super_required"))
            return
        if not output:
            self.state.toast(self.t("super.output_required"))
            return
        self.state.set_status(self.t("build.building_super"))

        def done(result, error):
            if self.report_done(error, self.t("build.super_done")):
                self.super_status.setText(f"{self.t('build.super_done')}: {result.get('output', output)}")

        self.run_bg(self.state.builder.build_super, mapping, output, done=done)

    # =================================================================
    # Boot
    # =================================================================
    def _build_boot_tab(self) -> QWidget:
        t = self.t
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        card = Card()
        card.add(SectionHeader(t("boot.operations"), glyph="◈"))
        self.boot_image = QLineEdit()
        self.boot_image.setPlaceholderText(t("boot.image"))
        card.add(path_row(self.boot_image, lambda: self.browse_file(self.boot_image)))
        self.boot_unpack = QLineEdit()
        self.boot_unpack.setPlaceholderText(t("boot.unpack_dir"))
        card.add(path_row(self.boot_unpack, lambda: self.browse_dir(self.boot_unpack)))
        self.boot_output = QLineEdit()
        self.boot_output.setPlaceholderText(t("boot.output_image"))
        card.add(path_row(self.boot_output, lambda: self.save_file(self.boot_output, file_filter="Images (*.img);;All files (*)")))

        buttons = QHBoxLayout()
        unpack = theme.make_button(t("boot.unpack"), "filled", "⇩")
        unpack.clicked.connect(self._boot_unpack)
        repack = theme.make_button(t("boot.repack"), "tonal", "⇧")
        repack.clicked.connect(self._boot_repack)
        patch = theme.make_button(t("boot.patch_verity"), "outlined", "⚙")
        patch.clicked.connect(self._boot_patch)
        buttons.addWidget(unpack)
        buttons.addWidget(repack)
        buttons.addWidget(patch)
        buttons.addStretch(1)
        card.add_layout(buttons)
        self.boot_status = muted("")
        card.add(self.boot_status)
        layout.addWidget(card)

        fstab_card = Card()
        fstab_card.add(SectionHeader("fstab", t("boot.hint"), glyph="≡"))
        self.fstab_list = QListWidget()
        self.fstab_list.setMinimumHeight(120)
        fstab_card.add(self.fstab_list)
        find = theme.make_button(t("common.refresh"), "outlined", "⌕")
        find.clicked.connect(self._find_fstabs)
        fstab_card.add(find)
        self.boot_result = read_only_text(120)
        fstab_card.add(self.boot_result)
        layout.addWidget(fstab_card)
        layout.addStretch(1)
        return page

    def _boot_unpack(self) -> None:
        image = self.boot_image.text().strip()
        out = self.boot_unpack.text().strip()
        if not image or not out:
            self.state.toast(self.t("boot.required"))
            return
        self.state.set_status(self.t("boot.unpacking"))

        def done(result, error):
            if self.report_done(error, self.t("boot.unpack_done")):
                self.boot_status.setText(f"{self.t('boot.unpack_done')}: {result.get('output', out)}")
                self._find_fstabs()

        self.run_bg(self.state.boot.unpack, image, out, done=done)

    def _boot_repack(self) -> None:
        unpack = self.boot_unpack.text().strip()
        output = self.boot_output.text().strip()
        if not unpack or not output:
            self.state.toast(self.t("boot.required_repack"))
            return
        self.state.set_status(self.t("boot.repacking"))

        def done(result, error):
            if self.report_done(error, self.t("boot.repack_done")):
                self.boot_status.setText(f"{self.t('boot.repack_done')}: {result.get('output', output)}")

        self.run_bg(self.state.boot.repack, unpack, output, done=done)

    def _find_fstabs(self) -> None:
        unpack = self.boot_unpack.text().strip()
        self.fstab_list.clear()
        if not unpack or not Path(unpack).exists():
            return
        try:
            for path in self.state.boot.find_fstab_files(unpack):
                self.fstab_list.addItem(path)
        except Exception as exc:
            self.boot_status.setText(str(exc))

    def _boot_patch(self) -> None:
        unpack = self.boot_unpack.text().strip()
        if not unpack:
            self.state.toast(self.t("boot.required_patch"))
            return
        self.state.set_status(self.t("boot.patching"))

        def work():
            fstabs = self.state.boot.find_fstab_files(unpack)
            if not fstabs:
                raise RuntimeError(self.t("boot.fstab_none"))
            return [self.state.boot.patch_fstab_remove_verity(path) for path in fstabs]

        def done(result, error):
            if error:
                self.boot_status.setText(str(error))
                self.state.toast(str(error))
                return
            self.boot_status.setText(f"{self.t('boot.patch_done')}: {len(result)}")
            self.state.toast(self.t("boot.patch_done"))
            self.boot_result.setPlainText(
                "\n".join(f"{item.get('file')}: {item.get('changed_lines')} lines" for item in result)
            )
            self._find_fstabs()

        self.run_bg(work, done=done)

    # =================================================================
    # Defaults
    # =================================================================
    def _apply_project_defaults(self) -> None:
        project = self.state.current_project
        if project is None:
            return
        self.zip_output.setText(str(project.output_dir / "IkarioROM-flashable.zip"))
        self.tar_output.setText(str(project.output_dir / "IkarioROM.tar"))
        self.image_source.setText(str(project.work_dir / "system"))
        self.image_output.setText(str(project.output_dir / "system.new.img"))
        self.super_output.setText(str(project.output_dir / "super.new.img"))
        self.boot_unpack.setText(str(project.work_dir / "boot_unpacked"))
        self.boot_output.setText(str(project.output_dir / "new-boot.img"))

    def on_show(self) -> None:
        self._apply_project_defaults()

    def on_project_changed(self) -> None:
        self._apply_project_defaults()
