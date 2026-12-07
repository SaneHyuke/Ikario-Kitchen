"""Dashboard: resumo do workspace, dispositivo/kernel e gestão de projetos."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import flet as ft

from core.config import get_platform_key
from core.props import read_build_prop
from ui.components.cards import metric_card, quick_action_card
from ui.theme import (
    ACCENT,
    BORDER,
    CARD_ALT,
    MUTED,
    SUCCESS,
    TEXT,
    WARNING,
    card,
    divider,
    input_field,
    outlined_button,
    page_title,
    primary_button,
    scroll_column,
    section_title,
)
from ui.views.base_view import BaseView

NA = "N/A"


def _find_build_prop(project) -> Optional[Path]:
    """Procura build.prop no projeto atual (work -> output -> input)."""
    if project is None:
        return None
    bases = [project.work_dir, project.output_dir, project.input_dir]
    for base in bases:
        for relative in ("system/build.prop", "build.prop", "vendor/build.prop", "product/build.prop"):
            candidate = base / relative
            if candidate.exists():
                return candidate
    for base in bases:
        try:
            for found in base.rglob("build.prop"):
                return found
        except Exception:
            continue
    return None


def _read_props(project) -> Dict[str, str]:
    path = _find_build_prop(project)
    if path is None:
        return {}
    try:
        return read_build_prop(path)
    except Exception as exc:
        from core.logger import get_logger

        get_logger().warning("Could not read %s: %s", path, exc)
        return {}


def _first(props: Dict[str, str], *keys: str) -> str:
    for key in keys:
        value = props.get(key, "").strip()
        if value:
            return value
    return NA


def _info_column(rows: List[Tuple[str, str]]) -> ft.Column:
    """Coluna de rótulo/valor usada nos cards Device e Kernel."""
    return ft.Column(
        [
            ft.Row(
                [
                    ft.Text(label, size=11, color=MUTED, width=155),
                    ft.Text(str(value), size=12, color=TEXT, expand=True, selectable=True),
                ],
                spacing=8,
            )
            for label, value in rows
        ],
        spacing=7,
        expand=True,
    )


class DashboardView(BaseView):
    view_key = "dashboard"

    def build(self) -> ft.Control:
        t = self.t
        state = self.state
        state.refresh_projects()

        name_field = input_field(t("dashboard.new_project"), width=340)
        projects = list(state.projects)
        current = state.current_project.name if state.current_project else t("header.project_none")
        ok_count, total_count = state.binary_counts()
        platform = get_platform_key()
        log_lines = len(state.logs)

        # Partições detectadas no projeto ativo.
        found: Dict[str, str] = {}
        if state.current_project:
            try:
                found = state.extractor.find_known_partitions(state.current_project.work_dir)
            except Exception:
                found = {}

        props = _read_props(state.current_project)
        release = _first(props, "ro.build.version.release", "ro.build.version.release_or_codename")
        sdk = _first(props, "ro.build.version.sdk")
        android = release if release == NA else (f"{release} (API {sdk})" if sdk != NA else release)
        model = _first(props, "ro.product.model", "ro.product.system.model")
        sku = _first(props, "ro.boot.product.hardware.sku", "ro.product.system.sku")
        model_sku = model if sku == NA or sku == model else f"{model} · {sku}"

        device_rows = [
            (t("dashboard.device.name"), _first(props, "ro.product.name", "ro.product.system.name")),
            (t("dashboard.device.model"), model_sku),
            (t("dashboard.device.manufacturer"), _first(props, "ro.product.manufacturer", "ro.product.system.manufacturer")),
            (t("dashboard.device.codename"), _first(props, "ro.product.device", "ro.product.system.device")),
            (t("dashboard.device.soc"), _first(props, "ro.board.platform", "ro.hardware", "ro.product.board")),
            (t("dashboard.device.android"), android),
            (t("dashboard.device.security_patch"), _first(props, "ro.build.version.security_patch")),
            (t("dashboard.device.build"), _first(props, "ro.build.display.id", "ro.build.id")),
        ]

        filesystems = set()
        if state.current_project:
            for image in state.extractor.list_images(state.current_project.work_dir)[:12]:
                try:
                    fs = state.partitions.detect_fs(image)
                except Exception:
                    continue
                if fs in ("ext4", "f2fs", "erofs"):
                    filesystems.add(fs)
        compression = _first(props, "ro.build.compression", "ro.build.erofs.compression", "ro.build.fsys.comp")
        secure = props.get("ro.secure", "").strip()
        debuggable = props.get("ro.debuggable", "").strip()
        if secure:
            protection = ("Enforced" if secure == "1" else "Open")
            if debuggable == "1":
                protection += " (debuggable)"
        else:
            protection = NA

        kernel_rows = [
            (t("dashboard.kernel.version"), _first(props, "ro.kernel.version", "kernel.version")),
            (t("dashboard.kernel.source"), _first(props, "ro.kernel.source", "ro.build.kernel.source")),
            (t("dashboard.kernel.filesystems"), " · ".join(sorted(filesystems)) if filesystems else NA),
            (t("dashboard.kernel.compression"), compression),
            (t("dashboard.kernel.protection"), protection),
        ]

        def create_project(_):
            name = (name_field.value or "").strip()
            if not name:
                state.toast(t("dashboard.name_required"))
                return
            try:
                state.create_project(name)
                name_field.value = ""
                state.toast(t("dashboard.created") + f": {state.current_project.name}")
            except Exception as exc:
                state.toast(str(exc))
                state.log_line(str(exc), logging.ERROR)

        def delete_project(_):
            if not state.current_project:
                state.toast(t("dashboard.no_projects"))
                return
            name = state.current_project.name
            try:
                state.delete_project(name)
                state.toast(t("dashboard.deleted") + f": {name}")
            except Exception as exc:
                state.toast(str(exc))
                state.log_line(str(exc), logging.ERROR)

        def clean_project(_):
            if not state.current_project:
                state.toast(t("dashboard.no_projects"))
                return
            try:
                state.project_manager.clean_project(state.current_project.name, keep_input=True)
                state.set_status(t("dashboard.cleaned"))
                state.toast(t("dashboard.cleaned"))
            except Exception as exc:
                state.toast(str(exc))
                state.log_line(str(exc), logging.ERROR)

        def refresh(_):
            state.refresh_projects()
            state.project_changed()
            self.refresh()

        project_rows: list[ft.Control] = []
        for project in projects:
            is_current = state.current_project and project.name == state.current_project.name

            def make_open(name: str):
                def _open(_):
                    state.select_project(name)

                return _open

            project_rows.append(
                ft.Container(
                    bgcolor=CARD_ALT if is_current else "#181818",
                    border=ft.Border.all(1, ACCENT if is_current else BORDER),
                    border_radius=10,
                    padding=12,
                    content=ft.Row(
                        [
                            ft.Row(
                                [
                                    ft.Icon(ft.Icons.FOLDER, color=ACCENT if is_current else MUTED),
                                    ft.Column(
                                        [
                                            ft.Text(project.name, weight=ft.FontWeight.BOLD),
                                            ft.Text(project.path, size=11, color=MUTED, selectable=True),
                                        ],
                                        spacing=2,
                                    ),
                                ],
                                spacing=10,
                                expand=True,
                            ),
                            ft.Text(project.updated_at[:19].replace("T", " "), size=11, color=MUTED),
                            ft.TextButton(t("common.open"), on_click=make_open(project.name)),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        wrap=True,
                    ),
                )
            )

        quick_actions = [
            (t("nav.extractor"), t("dashboard.extractor_hint"), ft.Icons.FOLDER_ZIP, "extractor"),
            (t("nav.partitions"), t("dashboard.partitions_hint"), ft.Icons.STORAGE, "partitions"),
            (t("nav.boot"), t("dashboard.boot_hint"), ft.Icons.MEMORY, "boot"),
            (t("nav.build"), t("dashboard.build_hint"), ft.Icons.BUILD, "build"),
        ]
        action_cards = [
            quick_action_card(title, hint, icon, lambda _e, key=key: state.navigate(key))
            for title, hint, icon, key in quick_actions
        ]

        binary_color = SUCCESS if ok_count == total_count else WARNING
        project_hint = current if current != t("header.project_none") else t("dashboard.no_projects_short")
        platform_hint = f"{platform} · {ok_count}/{total_count} {t('header.binaries')}"

        return scroll_column(
            [
                page_title(t("dashboard.title"), t("dashboard.summary")),
                # --- workspace summary (CRB-style) ---
                card(
                    ft.Column(
                        [
                            section_title(t("dashboard.summary")),
                            ft.Row(
                                [
                                    metric_card(t("dashboard.summary.projects"), str(len(projects)), project_hint, ACCENT),
                                    metric_card(
                                        t("dashboard.summary.partitions"),
                                        str(len(found)),
                                        t("dashboard.summary.partitions_hint"),
                                        SUCCESS if found else MUTED,
                                    ),
                                    metric_card(
                                        t("dashboard.summary.platform"),
                                        platform,
                                        platform_hint,
                                        binary_color,
                                    ),
                                ],
                                wrap=True,
                                spacing=12,
                            ),
                        ],
                        spacing=10,
                    )
                ),
                # --- device ---
                card(
                    ft.Column(
                        [
                            ft.Row(
                                [
                                    section_title(t("dashboard.summary.device")),
                                    ft.Text(t("dashboard.summary.device_hint"), size=11, color=MUTED),
                                ],
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                                wrap=True,
                            ),
                            divider(),
                            ft.Row(
                                [_info_column(device_rows[:4]), _info_column(device_rows[4:])],
                                spacing=24,
                                wrap=True,
                            ),
                        ],
                        spacing=10,
                    )
                ),
                # --- kernel ---
                card(
                    ft.Column(
                        [
                            section_title(t("dashboard.summary.kernel")),
                            divider(),
                            ft.Row(
                                [_info_column(kernel_rows[:3]), _info_column(kernel_rows[3:])],
                                spacing=24,
                                wrap=True,
                            ),
                        ],
                        spacing=10,
                    )
                ),
                # --- project management ---
                card(
                    ft.Column(
                        [
                            section_title(t("dashboard.create_project")),
                            ft.Row(
                                [
                                    name_field,
                                    primary_button(t("common.create"), create_project, icon=ft.Icons.ADD),
                                    outlined_button(t("common.clean"), clean_project, icon=ft.Icons.CLEANING_SERVICES),
                                    outlined_button(t("common.delete"), delete_project, icon=ft.Icons.DELETE_OUTLINE),
                                    outlined_button(t("common.refresh"), refresh, icon=ft.Icons.REFRESH),
                                ],
                                wrap=True,
                                spacing=10,
                            ),
                        ],
                        spacing=10,
                    )
                ),
                card(
                    ft.Column(
                        [
                            ft.Row(
                                [section_title(t("dashboard.projects")), ft.Text(f"{len(projects)}", color=MUTED)],
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            ),
                            divider(),
                            ft.Column(project_rows or [ft.Text(t("dashboard.no_projects"), color=MUTED)], spacing=8),
                        ],
                        spacing=10,
                    )
                ),
                card(
                    ft.Column(
                        [
                            section_title(t("dashboard.quick_actions")),
                            ft.Row(action_cards, wrap=True, spacing=12),
                        ],
                        spacing=10,
                    )
                ),
            ]
        )

    def on_show(self) -> None:
        self.state.refresh_projects()
