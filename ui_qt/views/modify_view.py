"""Modification workspace: debloater, Samsung CSC, build.prop and patcher."""
from __future__ import annotations

import json
import logging
import shutil
from pathlib import Path
from typing import List, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from core.props import read_build_prop, write_build_prop

from .. import theme
from ..widgets import Card, SectionHeader, hint, muted, path_row, read_only_text
from .base_view import BaseView


class ModifyView(BaseView):
    view_key = "modify"

    def __init__(self, state, parent: Optional[QWidget] = None):
        super().__init__(state, parent)
        self._build()
        self._apply_project_defaults()

    def _build(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_debloater_tab(), self.t("tweaks.debloater"))
        self.tabs.addTab(self._build_csc_tab(), self.t("tweaks.csc"))
        self.tabs.addTab(self._build_prop_tab(), self.t("tweaks.prop_editor"))
        self.tabs.addTab(self._build_patcher_tab(), self.t("patching.title"))
        layout.addWidget(self.tabs)

    # =================================================================
    # Debloater
    # =================================================================
    def _build_debloater_tab(self) -> QWidget:
        t = self.t
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        self._debloat_entries: List[dict] = []

        card = Card()
        card.add(SectionHeader(t("tweaks.debloater"), glyph="✂"))
        self.debloat_root = QLineEdit()
        self.debloat_root.setPlaceholderText(t("tweaks.system_root"))
        self.debloat_root.setText(self._default_debloat_root())
        card.add(path_row(self.debloat_root, lambda: self.browse_dir(self.debloat_root)))

        filters = QHBoxLayout()
        self.debloat_category = QComboBox()
        self.debloat_category.addItem(t("debloater.all"), "")
        for category in self.state.debloater.categories():
            self.debloat_category.addItem(category, category)
        self.debloat_category.currentIndexChanged.connect(lambda _=0: self._reload_packages())
        filters.addWidget(QLabel(t("tweaks.category")))
        filters.addWidget(self.debloat_category)
        self.debloat_search = QLineEdit()
        self.debloat_search.setPlaceholderText(t("debloater.search"))
        self.debloat_search.textChanged.connect(lambda _text: self._reload_packages())
        filters.addWidget(self.debloat_search, 1)
        scan = theme.make_button(t("tweaks.scan"), "outlined", "⌕")
        scan.clicked.connect(self._scan_debloat)
        filters.addWidget(scan)
        card.add_layout(filters)

        self.debloat_list = QListWidget()
        self.debloat_list.setMinimumHeight(220)
        card.add(self.debloat_list)

        actions = QHBoxLayout()
        remove = theme.make_button(t("tweaks.remove"), "filled", "⌫")
        remove.clicked.connect(self._remove_packages)
        restore = theme.make_button(t("common.restore"), "outlined", "↺")
        restore.clicked.connect(self._restore_backup)
        actions.addWidget(remove)
        actions.addWidget(restore)
        actions.addStretch(1)
        card.add_layout(actions)
        self.debloat_status = muted("")
        card.add(self.debloat_status)
        layout.addWidget(card)
        layout.addStretch(1)
        self._reload_packages()
        return page

    def _default_debloat_root(self) -> str:
        project = self.state.current_project
        if not project:
            return ""
        for candidate in (
            project.work_dir / "extracted" / "system",
            project.work_dir / "system",
            project.dir / "system",
        ):
            if candidate.exists():
                return str(candidate)
        return ""

    def _refresh_debloat_categories(self) -> None:
        current = self.debloat_category.currentData()
        categories = sorted({str(e.get("category", "other")) for e in self._debloat_entries})
        self.debloat_category.blockSignals(True)
        self.debloat_category.clear()
        self.debloat_category.addItem(self.t("debloater.all"), "")
        for category in categories:
            self.debloat_category.addItem(category, category)
        index = self.debloat_category.findData(current)
        self.debloat_category.setCurrentIndex(index if index >= 0 else 0)
        self.debloat_category.blockSignals(False)

    def _reload_packages(self) -> None:
        if not hasattr(self, "debloat_list"):
            return
        self.debloat_list.clear()
        category = self.debloat_category.currentData() or ""
        needle = self.debloat_search.text().strip().lower()

        if self._debloat_entries:
            entries = self._debloat_entries
        elif not self.debloat_root.text().strip():
            # Sem raiz escolhida: mostra o catálogo inicial.
            cat = self.debloat_category.currentText()
            entries = [
                {"package": p, "category": "catalog", "paths": [], "size": 0}
                for p in self.state.debloater.entries(cat)
            ]
        else:
            entries = []

        shown = 0
        for entry in entries:
            package = str(entry.get("package", ""))
            if needle and needle not in package.lower():
                continue
            if category and str(entry.get("category", "")) != category:
                continue
            paths = entry.get("paths") or []
            size = int(entry.get("size") or 0)
            label = package
            if self._debloat_entries:
                label += f"   [{entry.get('category', 'other')}]  {len(paths)} apk · {size / 1024 / 1024:.1f} MB"
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, package)
            if paths:
                item.setToolTip("\n".join(str(x) for x in paths[:10]))
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.debloat_list.addItem(item)
            shown += 1
        self.debloat_status.setText(f"{shown} {self.t('debloater.found')}")

    def _scan_debloat(self) -> None:
        root = self.debloat_root.text().strip()
        if not root:
            self.state.toast(self.t("tweaks.system_required"))
            return
        self.debloat_status.setText(self.t("debloater.scanning"))
        self.state.set_status(self.t("debloater.scanning"))
        self.run_bg(self.state.debloater.scan_installed, root, done=self._scan_done)

    def _scan_done(self, result, error) -> None:
        if error:
            self.debloat_status.setText(str(error))
            self.state.toast(str(error))
            return
        self._debloat_entries = list(result or [])
        self._refresh_debloat_categories()
        self._reload_packages()
        message = f"{len(self._debloat_entries)} {self.t('debloater.found')}"
        self.debloat_status.setText(message)
        self.state.log(f"[OK] {message}", logging.INFO)
        self.state.toast(message)

    def _remove_packages(self) -> None:
        root = self.debloat_root.text().strip()
        if not root:
            self.state.toast(self.t("tweaks.system_required"))
            return
        selected = [
            str(self.debloat_list.item(i).data(Qt.ItemDataRole.UserRole) or self.debloat_list.item(i).text())
            for i in range(self.debloat_list.count())
            if self.debloat_list.item(i).checkState() == Qt.CheckState.Checked
        ]
        if not selected:
            self.state.toast(self.t("tweaks.select_packages"))
            return
        backup = Path(root).parent / "debloat_backup"
        self.state.set_status(self.t("tweaks.removing"))

        def done(result, error):
            if error:
                self.state.toast(str(error))
                self.debloat_status.setText(str(error))
                return
            message = (
                f"{self.t('tweaks.removed')}: {len(result.get('removed', []))} | "
                f"{self.t('tweaks.not_found')}: {len(result.get('not_found', []))}"
            )
            self.debloat_status.setText(message)
            self.state.toast(message)
            self._scan_debloat()

        self.run_bg(self.state.debloater.remove_packages, root, selected, backup_dir=backup, done=done)

    def _restore_backup(self) -> None:
        root = self.debloat_root.text().strip()
        if not root:
            self.state.toast(self.t("tweaks.system_required"))
            return
        backup = Path(root).parent / "debloat_backup"
        if not backup.exists():
            self.state.toast(self.t("tweaks.not_found"))
            return
        try:
            count = sum(1 for p in backup.rglob("*") if p.is_file())
            shutil.copytree(backup, root, dirs_exist_ok=True)
            message = f"{self.t('common.restore')}: {count}"
            self.debloat_status.setText(message)
            self.state.toast(message)
            self.state.log(f"[OK] {message}", logging.INFO)
            if self._debloat_entries:
                self._scan_debloat()
        except Exception as exc:
            self.state.toast(str(exc))

    # =================================================================
    # Samsung CSC
    # =================================================================
    def _build_csc_tab(self) -> QWidget:
        t = self.t
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        card = Card()
        card.add(SectionHeader(t("tweaks.csc"), t("csc.presets"), glyph="✦"))
        self.csc_path = QLineEdit()
        self.csc_path.setPlaceholderText(t("tweaks.csc_file"))
        card.add(path_row(self.csc_path, lambda: self.browse_file(self.csc_path, file_filter="XML (*.xml);;All files (*)")))

        load_row = QHBoxLayout()
        load = theme.make_button(t("tweaks.csc_load"), "filled", "⇩")
        load.clicked.connect(self._load_csc)
        apply_selected = theme.make_button(t("tweaks.csc_apply"), "tonal", "✓")
        apply_selected.clicked.connect(self._apply_csc_presets)
        load_row.addWidget(load)
        load_row.addWidget(apply_selected)
        load_row.addStretch(1)
        card.add_layout(load_row)
        self.csc_status = muted("")
        card.add(self.csc_status)

        card.add(SectionHeader(t("tweaks.csc_presets"), glyph="◇"))
        self.csc_presets = QListWidget()
        self.csc_presets.setMinimumHeight(120)
        self.csc_presets.setMaximumHeight(150)
        self.csc_presets.itemDoubleClicked.connect(self._apply_single_preset)
        for name, updates in self.state.samsung_csc.list_presets().items():
            item = QListWidgetItem(f"{name}  ({', '.join(updates.keys())})")
            item.setData(Qt.ItemDataRole.UserRole, name)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.csc_presets.addItem(item)
        card.add(self.csc_presets)
        card.add(hint(t("tweaks.csc_select_preset") + " · " + t("tweaks.csc_one_click")))

        card.add(SectionHeader(t("tweaks.csc_features"), glyph="≡"))
        self.csc_features = read_only_text(200)
        card.add(self.csc_features)
        layout.addWidget(card)
        layout.addStretch(1)
        return page

    def _load_csc(self) -> None:
        path = self.csc_path.text().strip()
        if not path:
            self.state.toast(self.t("tweaks.csc_required"))
            return
        self.state.set_status(self.t("tweaks.csc_loading"))

        def done(result, error):
            if error:
                self.state.toast(str(error))
                self.csc_status.setText(str(error))
                return
            features = result.get("features", {})
            self.csc_status.setText(
                f"{self.t('tweaks.csc_method')}: {result.get('method')} | {self.t('tweaks.csc_features')}: {len(features)}"
            )
            self.csc_features.setPlainText("\n".join(f"{key} = {value}" for key, value in list(features.items())[:400]))
            self.state.set_status(self.t("tweaks.csc_loaded"))

        self.run_bg(self.state.samsung_csc.load_cscfeature, path, done=done)

    def _apply_single_preset(self, item: QListWidgetItem) -> None:
        path = self.csc_path.text().strip()
        if not path:
            self.state.toast(self.t("tweaks.csc_required"))
            return
        name = item.data(Qt.ItemDataRole.UserRole)
        self.state.set_status(self.t("tweaks.csc_applying"))

        def done(result, error):
            if error:
                self.state.toast(str(error))
                return
            self.state.toast(f"{self.t('tweaks.csc_applied')}: {name}")
            self._load_csc()

        self.run_bg(self.state.samsung_csc.apply_preset, path, name, True, done=done)

    def _apply_csc_presets(self) -> None:
        path = self.csc_path.text().strip()
        if not path:
            self.state.toast(self.t("tweaks.csc_required"))
            return
        names = [
            self.csc_presets.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.csc_presets.count())
            if self.csc_presets.item(i).checkState() == Qt.CheckState.Checked
        ]
        if not names:
            self.state.toast(self.t("tweaks.csc_select_preset"))
            return
        self.state.set_status(self.t("tweaks.csc_applying"))

        def done(result, error):
            if error:
                self.state.toast(str(error))
                return
            self.state.set_status(self.t("tweaks.csc_applied"))
            self.state.toast(f"{self.t('tweaks.csc_applied')}: {', '.join(names)}")
            self._load_csc()

        self.run_bg(self.state.samsung_csc.apply_presets, path, names, True, done=done)

    # =================================================================
    # build.prop
    # =================================================================
    def _build_prop_tab(self) -> QWidget:
        t = self.t
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        card = Card()
        card.add(SectionHeader(t("tweaks.prop_editor"), glyph="✎"))
        self.prop_path = QLineEdit()
        self.prop_path.setPlaceholderText(t("tweaks.prop_path"))
        card.add(path_row(self.prop_path, lambda: self.browse_file(self.prop_path, file_filter="build.prop (build.prop);;All files (*)")))

        buttons = QHBoxLayout()
        load = theme.make_button(t("tweaks.prop_load"), "tonal", "⇩")
        load.clicked.connect(self._load_prop)
        save = theme.make_button(t("common.save"), "filled", "✓")
        save.clicked.connect(self._save_prop)
        add_row = theme.make_button("+", "outlined")
        add_row.setFixedWidth(42)
        add_row.clicked.connect(self._add_prop_row)
        remove_row = theme.make_button("−", "outlined")
        remove_row.setFixedWidth(42)
        remove_row.clicked.connect(self._remove_prop_row)
        for button in (load, save, add_row, remove_row):
            buttons.addWidget(button)
        buttons.addStretch(1)
        card.add_layout(buttons)

        self.prop_table = QTableWidget(0, 2)
        self.prop_table.setHorizontalHeaderLabels([t("tweaks.key"), t("tweaks.value")])
        self.prop_table.verticalHeader().setVisible(False)
        self.prop_table.horizontalHeader().setStretchLastSection(True)
        self.prop_table.setColumnWidth(0, 340)
        self.prop_table.setMinimumHeight(300)
        card.add(self.prop_table)
        self.prop_status = muted("")
        card.add(self.prop_status)
        layout.addWidget(card)
        layout.addStretch(1)
        return page

    def _load_prop(self) -> None:
        path = self.prop_path.text().strip()
        if not path:
            self.state.toast(self.t("tweaks.prop_required"))
            return

        def done(props, error):
            if error:
                self.state.toast(str(error))
                return
            self.prop_table.setRowCount(0)
            for key, value in props.items():
                row = self.prop_table.rowCount()
                self.prop_table.insertRow(row)
                self.prop_table.setItem(row, 0, QTableWidgetItem(key))
                self.prop_table.setItem(row, 1, QTableWidgetItem(str(value)))
            self.prop_status.setText(f"{self.t('tweaks.prop_loaded')}: {len(props)}")

        self.run_bg(read_build_prop, path, done=done)

    def _save_prop(self) -> None:
        path = self.prop_path.text().strip()
        if not path:
            self.state.toast(self.t("tweaks.prop_required"))
            return
        updates = {}
        for row in range(self.prop_table.rowCount()):
            key_item = self.prop_table.item(row, 0)
            value_item = self.prop_table.item(row, 1)
            if key_item and key_item.text().strip():
                updates[key_item.text().strip()] = value_item.text() if value_item else ""
        if not updates:
            self.state.toast(self.t("tweaks.prop_required_fields"))
            return

        def done(result, error):
            if error:
                self.state.toast(str(error))
                return
            self.prop_status.setText(f"{self.t('tweaks.prop_saved')}: {len(updates)}")
            self.state.toast(self.t("tweaks.prop_saved"))

        self.run_bg(write_build_prop, path, updates, done=done)

    def _add_prop_row(self) -> None:
        row = self.prop_table.rowCount()
        self.prop_table.insertRow(row)
        self.prop_table.setItem(row, 0, QTableWidgetItem(""))
        self.prop_table.setItem(row, 1, QTableWidgetItem(""))

    def _remove_prop_row(self) -> None:
        row = self.prop_table.currentRow()
        if row >= 0:
            self.prop_table.removeRow(row)

    # =================================================================
    # Patcher
    # =================================================================
    def _build_patcher_tab(self) -> QWidget:
        t = self.t
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(14, 14, 14, 14)
        layout.setSpacing(12)

        apk_card = Card()
        apk_card.add(SectionHeader(t("patching.apk_tools"), glyph="◈"))
        self.apk_in = QLineEdit()
        self.apk_in.setPlaceholderText(t("patching.input"))
        apk_card.add(path_row(self.apk_in, self._browse_apk_input))
        self.apk_out = QLineEdit()
        self.apk_out.setPlaceholderText(t("patching.output"))
        apk_card.add(path_row(self.apk_out, lambda: self.save_file(self.apk_out)))
        apk_buttons = QHBoxLayout()
        align = theme.make_button(t("patching.zipalign"), "tonal", "⇔")
        align.clicked.connect(self._zipalign)
        sign = theme.make_button(t("patching.sign"), "filled", "✓")
        sign.clicked.connect(self._sign_apk)
        apk_buttons.addWidget(align)
        apk_buttons.addWidget(sign)
        apk_buttons.addStretch(1)
        apk_card.add_layout(apk_buttons)
        apk_card.add(hint(t("patching.apk_hint")))
        layout.addWidget(apk_card)

        services_card = Card()
        services_card.add(SectionHeader(t("patching.framework"), glyph="⚙"))
        self.services_jar = QLineEdit()
        self.services_jar.setPlaceholderText(t("patching.services_jar"))
        services_card.add(path_row(self.services_jar, lambda: self.browse_file(self.services_jar)))
        self.patch_work = QLineEdit()
        self.patch_work.setPlaceholderText(t("patching.work_dir"))
        services_card.add(path_row(self.patch_work, lambda: self.browse_dir(self.patch_work)))
        patch_button = theme.make_button(t("patching.patch_services"), "filled", "⚙")
        patch_button.clicked.connect(self._patch_services)
        services_card.add(patch_button)
        services_card.add(hint(t("patching.framework_hint")))
        layout.addWidget(services_card)

        self.patch_status = muted("")
        layout.addWidget(self.patch_status)
        layout.addStretch(1)
        return page

    def _browse_apk_input(self) -> None:
        path = self.browse_file(self.apk_in, file_filter="APK/JAR/ZIP (*.apk *.jar *.zip);;All files (*)")
        if not path:
            return
        name = Path(path).name
        stem = Path(path).stem
        suffix = Path(path).suffix or ".apk"
        self.apk_out.setText(str(Path(path).with_name(f"{stem}_signed{suffix}")))
        self.patch_status.setText(name)

    def _run_patch(self, fn, *args, message_key: str) -> None:
        self.state.set_status(self.t(message_key))

        def done(result, error):
            if error:
                self.patch_status.setText(str(error))
                self.state.toast(str(error))
                return
            self.patch_status.setText(self.t(message_key))
            self.state.toast(self.t(message_key))

        self.run_bg(fn, *args, done=done)

    def _zipalign(self) -> None:
        if not self.apk_in.text().strip() or not self.apk_out.text().strip():
            self.state.toast(self.t("patching.required"))
            return
        self._run_patch(self.state.patching.zipalign, self.apk_in.text().strip(), self.apk_out.text().strip(), message_key="patching.zipalign_done")

    def _sign_apk(self) -> None:
        if not self.apk_in.text().strip() or not self.apk_out.text().strip():
            self.state.toast(self.t("patching.required"))
            return
        self._run_patch(self.state.patching.sign_apk, self.apk_in.text().strip(), self.apk_out.text().strip(), message_key="patching.sign_done")

    def _patch_services(self) -> None:
        jar = self.services_jar.text().strip()
        work = self.patch_work.text().strip()
        if not jar or not work:
            self.state.toast(self.t("patching.services_required"))
            return
        self.state.set_status(self.t("patching.patch_done"))

        def done(result, error):
            if error:
                self.patch_status.setText(str(error))
                self.state.toast(str(error))
                return
            patch = (result or {}).get("patch", {})
            count = int(patch.get("count", 0) or 0)
            message = (
                f"{self.t('patching.patch_done')}: {count}"
                if count
                else self.t("patching.patch_none")
            )
            for item in patch.get("methods", []):
                self.state.log(
                    f"[OK] {item.get('class', '')}.{item.get('method', '')} "
                    f"-> {item.get('returns', '')}",
                    logging.INFO,
                )
            for oat in (result or {}).get("retired_oat", []):
                self.state.log(
                    f"[OK] {self.t('patching.oat_retired')}: {oat}",
                    logging.INFO,
                )
            self.patch_status.setText(message)
            self.state.toast(message)
            self.state.log(
                f"[{'OK' if count else 'WARN'}] {message}",
                logging.INFO if count else logging.WARNING,
            )

        self.run_bg(self.state.patching.patch_services_jar, jar, work, done=done)

    # =================================================================
    # Project defaults
    # =================================================================
    def _apply_project_defaults(self) -> None:
        project = self.state.current_project
        if project is None:
            return
        if not self.debloat_root.text().strip():
            self.debloat_root.setText(str(project.work_dir / "system"))
        if not self.prop_path.text().strip():
            self.prop_path.setText(str(project.work_dir / "system" / "system" / "build.prop"))
        if not self.patch_work.text().strip():
            self.patch_work.setText(str(project.work_dir / "patch_work"))

    def on_show(self) -> None:
        self._apply_project_defaults()

    def on_project_changed(self) -> None:
        self._apply_project_defaults()
