"""Settings: language, binaries, plugins and environment details."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from core.config import get_platform_key

from .. import theme
from ..binaries_dialog import BinariesDialog
from ..widgets import Card, SectionHeader, KeyValueRow, data_table, hint, muted, table_item
from .base_view import BaseView


class SettingsView(BaseView):
    view_key = "settings"

    def __init__(self, state, parent: Optional[QWidget] = None):
        super().__init__(state, parent)
        self._build()
        self.refresh()

    def _build(self) -> None:
        t = self.t
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        content = QWidget()
        column = QVBoxLayout(content)
        column.setContentsMargins(8, 8, 8, 8)
        column.setSpacing(6)
        column.addWidget(SectionHeader(t("settings.title"), glyph="⚙", big=True))

        language_card = Card()
        language_card.add(SectionHeader(t("settings.language_section"), glyph="⌘"))
        self.language = QComboBox()
        locales = self.state.i18n.available_locales()
        for code in locales:
            self.language.addItem(code)
        current = self.state.i18n.locale if self.state.i18n.locale in locales else (locales[0] if locales else "pt_BR")
        self.language.setCurrentText(current)
        self.language.setFixedWidth(220)
        self.language.currentTextChanged.connect(self._change_locale)
        language_card.add(self.language)
        language_card.add(hint(t("settings.language")))
        column.addWidget(language_card)

        theme_card = Card()
        theme_card.add(SectionHeader(t("settings.theme_section"), glyph="◈"))
        self.theme_combo = QComboBox()
        self.theme_combo.addItem(t("theme.material"), "material")
        self.theme_combo.addItem(t("theme.cyber"), "cyber")
        self.theme_combo.setCurrentIndex(1 if theme.is_cyber_enabled() else 0)
        self.theme_combo.setFixedWidth(260)
        self.theme_combo.activated.connect(self._change_theme)
        theme_card.add(self.theme_combo)
        column.addWidget(theme_card)

        env_card = Card()
        env_card.add(SectionHeader(t("settings.environment"), glyph="◎"))
        self.env_rows = {}
        for key, label_key in (
            ("is_android", "settings.android"),
            ("has_root", "settings.root"),
            ("has_shizuku", "settings.shizuku"),
            ("storage_readable", "settings.storage_read"),
            ("storage_writable", "settings.storage_write"),
            ("suggested_base", "settings.suggested_base"),
        ):
            row = KeyValueRow(t(label_key))
            self.env_rows[key] = row
            env_card.add(row)
        self.env_note = muted("")
        env_card.add(self.env_note)
        column.addWidget(env_card)

        binaries_card = Card()
        binaries_head = QHBoxLayout()
        binaries_head.addWidget(SectionHeader(t("settings.binaries"), glyph="◈"), 1)
        self.binaries_badge = QLabel("")
        self.binaries_badge.setObjectName("Muted")
        binaries_head.addWidget(self.binaries_badge)
        check = theme.make_button(t("settings.check"), "tonal", "↻")
        check.clicked.connect(self.refresh_binaries)
        binaries_head.addWidget(check)
        manage = theme.make_button(t("binaries.manage"), "filled", "⇩")
        manage.clicked.connect(self._open_binaries_dialog)
        binaries_head.addWidget(manage)
        binaries_card.add_layout(binaries_head)
        self.binaries_table = data_table(
            [t("settings.tool"), t("settings.status"), t("settings.source"), t("settings.path")]
        )
        self.binaries_table.setMinimumHeight(300)
        binaries_card.add(self.binaries_table)
        binaries_card.add(hint(f"{t('settings.manifest')}: {self.state.binaries.manifest_path()}"))
        binaries_card.add(hint(t("settings.binaries_hint_detail")))
        column.addWidget(binaries_card)

        plugins_card = Card()
        plugins_head = QHBoxLayout()
        plugins_head.addWidget(SectionHeader(t("settings.plugins"), glyph="✦"), 1)
        refresh_plugins = theme.make_button(t("settings.refresh_plugins"), "tonal", "↻")
        refresh_plugins.clicked.connect(self.refresh_plugins)
        plugins_head.addWidget(refresh_plugins)
        toggle = theme.make_button(t("settings.toggle"), "outlined", "⇄")
        toggle.clicked.connect(self._toggle_plugin)
        plugins_head.addWidget(toggle)
        plugins_card.add_layout(plugins_head)
        self.plugins_list = QListWidget()
        self.plugins_list.setMinimumHeight(160)
        plugins_card.add(self.plugins_list)
        column.addWidget(plugins_card)

        column.addStretch(1)
        layout.addWidget(content)

    # ---------------- data ----------------
    def refresh(self) -> None:
        self.refresh_binaries()
        self.refresh_plugins()
        environment = self.state.storage_status()
        for key, row in self.env_rows.items():
            value = environment.get(key)
            row.set_value(str(value) if value is not None else "—")
        self.env_note.setText(self.state.storage_note())

    def refresh_binaries(self) -> None:
        statuses = self.state.binaries.status_all()
        self.binaries_table.setRowCount(0)
        for status in statuses:
            row = self.binaries_table.rowCount()
            self.binaries_table.insertRow(row)
            self.binaries_table.setItem(row, 0, table_item(status.name))
            self.binaries_table.setItem(
                row,
                1,
                table_item(
                    self.t("settings.ok") if status.exists else self.t("settings.missing"),
                    theme.SUCCESS if status.exists else theme.ERROR,
                ),
            )
            self.binaries_table.setItem(row, 2, table_item(status.source, theme.MUTED))
            self.binaries_table.setItem(row, 3, table_item(str(status.path) if status.path else "-", theme.MUTED))
        ok = sum(1 for status in statuses if status.exists)
        self.binaries_badge.setText(f"{get_platform_key()} · {ok}/{len(statuses)}")

    def refresh_plugins(self) -> None:
        self.plugins_list.clear()
        metas = self.state.plugin_metas()
        for meta in metas:
            item = QListWidgetItem(
                f"{meta.name}  v{meta.version}  ·  {'ON' if meta.enabled else 'OFF'}  ·  {meta.description or '-'}"
            )
            item.setData(Qt.ItemDataRole.UserRole, meta.name)  # Qt.UserRole
            item.setToolTip(f"{meta.path}\nHooks: {', '.join(meta.hooks) or '-'}")
            self.plugins_list.addItem(item)
        if not metas:
            item = QListWidgetItem(self.t("settings.no_plugins"))
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            self.plugins_list.addItem(item)

    # ---------------- actions ----------------
    def _open_binaries_dialog(self) -> None:
        dialog = BinariesDialog(self.state, self)
        dialog.exec()
        self.refresh_binaries()

    def _change_theme(self, _index: int = 0) -> None:
        cyber = self.theme_combo.currentData() == "cyber"
        app = QApplication.instance()
        if app is not None:
            theme.set_cyber_enabled(app, cyber)
        self.state.toast(self.t("theme.cyber") if cyber else self.t("theme.material"))

    def _change_locale(self, locale: str) -> None:
        if locale and locale != self.state.i18n.locale:
            self.state.set_locale(locale)

    def _toggle_plugin(self) -> None:
        item = self.plugins_list.currentItem()
        if item is None:
            self.state.toast(self.t("files.select_item"))
            return
        name = item.data(Qt.ItemDataRole.UserRole)
        for meta in self.state.plugin_metas():
            if meta.name != name:
                continue
            meta_path = Path(meta.path) / "plugin.json"
            data = {}
            if meta_path.exists():
                try:
                    data = json.loads(meta_path.read_text(encoding="utf-8"))
                except Exception:
                    data = {}
            data["name"] = meta.name
            data["enabled"] = not bool(data.get("enabled", meta.enabled))
            try:
                meta_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
                self.refresh_plugins()
            except Exception as exc:
                self.state.toast(str(exc))
            return

    def on_show(self) -> None:
        self.refresh()
