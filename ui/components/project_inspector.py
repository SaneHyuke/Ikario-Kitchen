"""Painel direito "Project Inspector" (projeto + extração), recolhível.

Estilo Material 3 Expressive: containers tonais, switches M3 e botões pílula.
"""
from __future__ import annotations

import logging
import threading

import flet as ft

from ui.state import AppState
from ui.theme import (
    BORDER,
    ERROR,
    MUTED,
    PRIMARY,
    PRIMARY_CONTAINER,
    RADIUS_CARD,
    SUCCESS,
    SURFACE_CONTAINER_HIGH,
    TEXT,
    divider,
    input_field,
    m3_button_style,
    section_header,
    section_title,
    tonal_icon_box,
)


class ProjectInspector:
    """Inspetor de projeto exibido na coluna direita do shell.

    Os controles são reconstruídos junto com o shell; ``state.inspector`` aponta
    sempre para a instância ativa, permitindo que header/sidebar/views compartilhem
    o mesmo estado de projeto.
    """

    def __init__(self, state: AppState, width: int = 320):
        self.state = state
        self.width = width
        self.collapsed = False

        self.name_field = input_field(state.t("project_inspector.name"), width=width - 32)
        self.project_dropdown = ft.Dropdown(
            label=state.t("project_inspector.existing"),
            width=width - 32,
            options=[],
            on_select=self._project_selected,
        )
        self.source_field = input_field(state.t("project_inspector.rom_file"), width=width - 32)
        self.status_text = ft.Text("", size=11, color=MUTED)

        def m3_switch(key: str, label: str) -> ft.Switch:
            return ft.Switch(
                label=label,
                value=state.extract_options.get(key, False),
                on_change=self._option_changed(key),
                active_color=PRIMARY,
                active_track_color=PRIMARY_CONTAINER,
                inactive_thumb_color=MUTED,
                inactive_track_color=SURFACE_CONTAINER_HIGH,
                label_text_style=ft.TextStyle(color=TEXT, size=12),
            )

        self.switches = {
            "keep_super": m3_switch("keep_super", state.t("project_inspector.keep_super")),
            "keep_samsung_tar": m3_switch("keep_samsung_tar", state.t("project_inspector.keep_tar")),
            "verify_md5": m3_switch("verify_md5", state.t("project_inspector.verify_md5")),
            "unpack_only": m3_switch("unpack_only", state.t("project_inspector.unpack_only")),
        }

        self.toggle_button = ft.IconButton(
            icon=ft.Icons.KEYBOARD_ARROW_LEFT,
            tooltip=state.t("project_inspector.collapse"),
            on_click=self.toggle,
        )
        self.body = ft.Column(spacing=12, scroll=ft.ScrollMode.AUTO, expand=True)
        self.body.controls = self._sections()
        self.container = ft.Container(
            width=width,
            bgcolor=SURFACE_CONTAINER_HIGH,
            border=ft.Border.all(1, BORDER),
            border_radius=RADIUS_CARD,
            padding=ft.Padding.symmetric(horizontal=14, vertical=14),
            animate_opacity=180,
            content=ft.Column(
                [
                    ft.Row(
                        [
                            tonal_icon_box(
                                ft.Icons.FOLDER_SPECIAL, color=PRIMARY, size=40, icon_size=20
                            ),
                            section_header(
                                state.t("project_inspector.title"),
                                size=20,
                                icon=None,
                                expand=True,
                            ),
                            self.toggle_button,
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        spacing=10,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    divider(),
                    self.body,
                ],
                spacing=10,
                expand=True,
            ),
        )
        state.inspector = self
        self.refresh()

    # ---------------- seções ----------------
    def _sections(self) -> list[ft.Control]:
        t = self.state.t
        return [
            ft.Column(
                [
                    section_title(t("project_inspector.section.project")),
                    self.name_field,
                    ft.Row(
                        [
                            ft.Button(
                                content=t("project_inspector.create"),
                                icon=ft.Icons.ADD,
                                style=m3_button_style("filled"),
                                on_click=self._create_project,
                                expand=True,
                            ),
                            ft.IconButton(
                                icon=ft.Icons.DELETE_OUTLINE,
                                tooltip=t("project_inspector.delete"),
                                on_click=self._delete_project,
                            ),
                        ],
                        spacing=6,
                    ),
                    self.project_dropdown,
                ],
                spacing=8,
            ),
            divider(),
            ft.Column(
                [
                    section_title(t("project_inspector.section.extract")),
                    *self.switches.values(),
                    ft.Row(
                        [
                            ft.Button(
                                content=t("project_inspector.select_rom"),
                                icon=ft.Icons.FOLDER_OPEN,
                                style=m3_button_style("tonal"),
                                on_click=self._pick_source,
                                expand=True,
                            ),
                        ],
                        spacing=6,
                    ),
                    self.source_field,
                    ft.Button(
                        content=t("project_inspector.extract"),
                        icon=ft.Icons.INPUT,
                        style=m3_button_style("filled"),
                        on_click=self._extract,
                        width=self.width - 32,
                    ),
                    self.status_text,
                ],
                spacing=8,
            ),
        ]

    # ---------------- eventos ----------------
    def _option_changed(self, key: str):
        def handler(e) -> None:
            self.state.extract_options[key] = bool(e.control.value)

        return handler

    def _project_selected(self, e) -> None:
        name = e.control.value
        if name:
            self.state.select_project(name)

    def _create_project(self, _=None) -> None:
        t = self.state.t
        name = (self.name_field.value or "").strip()
        if not name:
            self.state.toast(t("dashboard.name_required"))
            return
        try:
            self.state.create_project(name)  # loga "[OK] Projeto <nome> criado"
            self.name_field.value = ""
            self.state.toast(t("project_inspector.created") + f": {name}")
            self.state.safe_update()
        except Exception as exc:
            self.state.toast(str(exc))
            self.state.log_line(str(exc), logging.ERROR)

    def _delete_project(self, _=None) -> None:
        t = self.state.t
        name = self.project_dropdown.value or (self.state.current_project.name if self.state.current_project else None)
        if not name:
            self.state.toast(t("dashboard.no_projects"))
            return
        try:
            self.state.delete_project(name)
            self.state.toast(t("project_inspector.deleted") + f": {name}")
        except Exception as exc:
            self.state.toast(str(exc))
            self.state.log_line(str(exc), logging.ERROR)

    async def _pick_source(self, _=None) -> None:
        picker = self.state.pickers.get("file")
        if picker is None:
            self.state.toast(self.state.t("common.picker_unavailable"))
            return
        try:
            files = await picker.pick_files(allow_multiple=False)
        except Exception as exc:
            self.state.toast(str(exc))
            return
        if not files:
            return
        path = files[0].path
        if path:
            self.source_field.value = path
            self.state.safe_update()

    def _extract(self, _=None) -> None:
        t = self.state.t
        source = (self.source_field.value or "").strip()
        if not source:
            self.state.toast(t("extractor.source_required"))
            return
        project = self.state.current_project
        if project is None:
            self.state.toast(t("dashboard.no_projects"))
            return

        out = str(project.work_dir)
        options = dict(self.state.extract_options)
        self.state.set_status(t("project_inspector.extract_working"))
        self.state.set_progress(0.1)
        self.state.log_line(
            f"[..] {t('project_inspector.extract_working')}: {source} -> {out} | "
            f"keep_super={options['keep_super']}, keep_samsung_tar={options['keep_samsung_tar']}, "
            f"verify_md5={options['verify_md5']}, unpack_only={options['unpack_only']}"
        )

        def worker():
            try:
                return self.state.extractor.extract(source, out)
            except Exception:
                raise

        def done(result, error):
            self.state.set_progress(0.0 if error else 1.0)
            if error:
                message = f"[ERRO] {t('project_inspector.extract_failed')}: {error}"
                self.state.log_line(message, logging.ERROR)
                self.state.set_status(t("project_inspector.extract_failed"))
                self.state.toast(str(error))
                self.status_text.value = str(error)
                self.status_text.color = ERROR
            else:
                output = result.get("output", out) if isinstance(result, dict) else out
                message = f"[OK] {t('project_inspector.extract_done')}: {output}"
                self.state.log_line(message)
                self.state.set_status(t("project_inspector.extract_done"))
                self.state.toast(t("project_inspector.extract_done"))
                self.status_text.value = str(output)
                self.status_text.color = SUCCESS
            self.state.safe_update()

        def run():
            try:
                result = worker()
                done(result, None)
            except Exception as exc:
                done(None, exc)

        threading.Thread(target=run, daemon=True).start()

    # ---------------- controles ----------------
    def toggle(self, _=None) -> None:
        """Recolhe/expande o painel sem removê-lo do shell."""
        self.collapsed = not self.collapsed
        self.body.visible = not self.collapsed
        self.toggle_button.icon = ft.Icons.KEYBOARD_ARROW_RIGHT if self.collapsed else ft.Icons.KEYBOARD_ARROW_LEFT
        self.toggle_button.tooltip = self.state.t("project_inspector.expand")
        self.container.width = 44 if self.collapsed else self.width
        self.state.safe_update()

    def refresh(self) -> None:
        """Sincroniza dropdown e campos com o estado compartilhado."""
        names = [p.name for p in self.state.projects]
        self.project_dropdown.options = [ft.dropdown.Option(name) for name in names]
        current = self.state.current_project.name if self.state.current_project else None
        self.project_dropdown.value = current if current in names else (names[0] if names else None)
        if not self.source_field.value and self.state.current_project:
            source = self.state.current_project.source_file
            if source:
                self.source_field.value = source
        try:
            self.project_dropdown.update()
            self.source_field.update()
        except Exception:
            pass
