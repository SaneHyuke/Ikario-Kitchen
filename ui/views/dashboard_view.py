"""Dashboard: criação, importação e manutenção de projetos."""
from __future__ import annotations

from pathlib import Path

import flet as ft

from ui.components.cards import metric_card, quick_action_card
from ui.theme import ACCENT, ERROR, MUTED, SUCCESS, WARNING, card, divider, input_field, outlined_button, page_title, primary_button, scroll_column, section_title
from ui.views.base_view import BaseView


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
        log_lines = len(state.logs)

        def create_project(_):
            name = (name_field.value or "").strip()
            if not name:
                state.toast(t("dashboard.name_required"))
                return
            try:
                project = state.project_manager.create_project(name)
                state.current_project = project
                state.refresh_projects()
                state.set_status(t("dashboard.created") + f": {project.name}")
                state.toast(t("dashboard.created") + f": {project.name}")
                name_field.value = ""
                self.refresh()
            except Exception as exc:
                state.toast(str(exc))
                state.log_line(str(exc), 40)

        def delete_project(_):
            if not state.current_project:
                state.toast(t("dashboard.no_projects"))
                return
            name = state.current_project.name
            try:
                state.project_manager.delete_project(name)
                state.current_project = None
                state.refresh_projects()
                state.set_status(t("dashboard.deleted") + f": {name}")
                self.refresh()
            except Exception as exc:
                state.toast(str(exc))
                state.log_line(str(exc), 40)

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
                state.log_line(str(exc), 40)

        def refresh(_):
            state.refresh_projects()
            state.sidebar.refresh_projects() if hasattr(state, "sidebar") else None
            self.refresh()

        project_rows: list[ft.Control] = []
        for project in projects:
            is_current = state.current_project and project.name == state.current_project.name

            def make_open(name: str):
                def _open(_):
                    state.load_project(name)
                    if hasattr(state, "sidebar"):
                        state.sidebar.refresh_projects()
                    self.refresh()

                return _open

            project_rows.append(
                ft.Container(
                    bgcolor="#242424" if is_current else "#181818",
                    border=ft.Border.all(1, ACCENT if is_current else "#2C2C2C"),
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

        return scroll_column(
            [
                page_title(t("dashboard.title")),
                ft.Row(
                    [
                        metric_card(t("header.project"), current, t("dashboard.current"), ACCENT),
                        metric_card(t("header.binaries"), f"{ok_count}/{total_count}", t("dashboard.binaries_hint"), SUCCESS if ok_count == total_count else WARNING),
                        metric_card(t("log.title"), str(log_lines), t("dashboard.logs_hint"), ACCENT),
                    ],
                    wrap=True,
                    spacing=12,
                ),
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
