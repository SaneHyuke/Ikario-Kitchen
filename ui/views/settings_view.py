"""Configurações: idioma, binários, ambiente Android e plugins."""
from __future__ import annotations

import json
from pathlib import Path

import flet as ft

from core.config import get_platform_key
from ui.components.cards import metric_card
from ui.theme import (
    ACCENT,
    ERROR,
    MUTED,
    SUCCESS,
    SURFACE_CONTAINER_HIGH,
    WARNING,
    card,
    data_grid,
    divider,
    input_field,
    outlined_button,
    page_title,
    scroll_column,
    section_title,
)
from ui.views.base_view import BaseView


class SettingsView(BaseView):
    view_key = "settings"

    def build(self) -> ft.Control:
        t = self.t
        state = self.state
        locales = state.i18n.available_locales()
        current = state.i18n.locale if state.i18n.locale in locales else (locales[0] if locales else "pt_BR")
        language = ft.Dropdown(
            label=t("settings.language"),
            width=240,
            value=current,
            options=[ft.dropdown.Option(code) for code in locales],
            on_select=lambda e: state.change_locale(e.control.value) if e.control.value else None,
        )

        ok_count, total_count = state.binary_counts()
        table = data_grid(
            columns=[
                ft.DataColumn(ft.Text(t("settings.tool"))),
                ft.DataColumn(ft.Text(t("settings.status"))),
                ft.DataColumn(ft.Text(t("settings.source"))),
                ft.DataColumn(ft.Text(t("settings.path"))),
            ],
            rows=[],
        )

        def refresh_bins(_=None):
            table.rows.clear()
            for status in state.binaries.status_all():
                color = SUCCESS if status.exists else ERROR
                table.rows.append(
                    ft.DataRow(
                        cells=[
                            ft.DataCell(ft.Text(status.name)),
                            ft.DataCell(ft.Text(t("settings.ok") if status.exists else t("settings.missing"), color=color)),
                            ft.DataCell(ft.Text(status.source)),
                            ft.DataCell(ft.Text(str(status.path) if status.path else "-", size=11, selectable=True)),
                        ]
                    )
                )
            state.safe_update()

        refresh_bins()

        env = state.storage_status()
        env_lines = [
            f"{t('settings.android')}: {env.get('is_android')}",
            f"{t('settings.root')}: {env.get('has_root')}",
            f"{t('settings.shizuku')}: {env.get('has_shizuku')}",
            f"{t('settings.storage_read')}: {env.get('storage_readable')}",
            f"{t('settings.storage_write')}: {env.get('storage_writable')}",
            f"{t('settings.suggested_base')}: {env.get('suggested_base')}",
        ]
        env_text = ft.Text("\n".join(env_lines), color=MUTED, size=12, selectable=True)
        env_note = ft.Text(state.storage_note(), color=MUTED, size=12, selectable=True)

        plugins_list = ft.Column(spacing=6)

        def refresh_plugins(_=None):
            plugins_list.controls.clear()
            for meta in state.plugin_metas():
                def make_toggle(m=meta):
                    def _toggle(_e):
                        meta_path = Path(m.path) / "plugin.json"
                        data = {}
                        if meta_path.exists():
                            try:
                                data = json.loads(meta_path.read_text(encoding="utf-8"))
                            except Exception:
                                data = {}
                        data["name"] = m.name
                        data["enabled"] = not bool(data.get("enabled", m.enabled))
                        try:
                            meta_path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
                            refresh_plugins()
                        except Exception as exc:
                            state.toast(str(exc))
                    return _toggle

                color = SUCCESS if meta.enabled else MUTED
                plugins_list.controls.append(
                    card(
                        ft.Row(
                            [
                                ft.Column(
                                    [
                                        ft.Text(meta.name, weight=ft.FontWeight.BOLD),
                                        ft.Text(f"v{meta.version} · {meta.description or '-'}", size=11, color=MUTED),
                                        ft.Text(f"{t('settings.hooks')}: {', '.join(meta.hooks) or '-'}", size=11, color=MUTED),
                                    ],
                                    spacing=2,
                                    expand=True,
                                ),
                                ft.Text(t("settings.enabled") if meta.enabled else t("settings.disabled"), color=color, size=11),
                                outlined_button(t("settings.toggle"), make_toggle()),
                            ],
                            wrap=True,
                            spacing=8,
                        ),
                        bgcolor=SURFACE_CONTAINER_HIGH,
                    )
                )
            if not plugins_list.controls:
                plugins_list.controls.append(ft.Text(t("settings.no_plugins"), color=MUTED, size=12))
            state.safe_update()

        refresh_plugins()

        manifest_hint = str(state.binaries.base_dir / "manifest.json")
        return scroll_column(
            [
                page_title(t("settings.title")),
                ft.Row(
                    [
                        outlined_button(t("crb.script_manager"), lambda _: state.navigate("scripts"), icon=ft.Icons.CODE),
                        metric_card(t("header.platform"), get_platform_key(), t("settings.platform_hint"), ACCENT),
                        metric_card(t("header.binaries"), f"{ok_count}/{total_count}", t("settings.binaries_hint"), SUCCESS if ok_count == total_count else WARNING),
                    ],
                    wrap=True,
                    spacing=12,
                ),
                card(ft.Column([section_title(t("settings.language_section")), language], spacing=10)),
                card(
                    ft.Column(
                        [
                            section_title(t("settings.environment")),
                            env_text,
                            env_note,
                        ],
                        spacing=8,
                    )
                ),
                card(
                    ft.Column(
                        [
                            ft.Row(
                                [
                                    section_title(t("settings.binaries")),
                                    outlined_button(t("settings.check"), refresh_bins, icon=ft.Icons.REFRESH),
                                ],
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                wrap=True,
                            ),
                            ft.Container(content=ft.Column([table], scroll=ft.ScrollMode.AUTO), height=320),
                            divider(),
                            ft.Text(f"{t('settings.manifest')}: {manifest_hint}", size=11, color=MUTED, selectable=True),
                            ft.Text(t("settings.binaries_hint_detail"), size=11, color=MUTED),
                        ],
                        spacing=10,
                    )
                ),
                card(
                    ft.Column(
                        [
                            ft.Row(
                                [
                                    section_title(t("settings.plugins")),
                                    outlined_button(t("settings.refresh_plugins"), refresh_plugins, icon=ft.Icons.REFRESH),
                                ],
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                wrap=True,
                            ),
                            plugins_list,
                        ],
                        spacing=10,
                    )
                ),
            ]
        )
