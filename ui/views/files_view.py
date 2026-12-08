"""Arquivos e imagens: navegador do projeto + sub-abas de extração.

Espelha a aba "Arquivos e imagens" do CRB Kitchen: um explorador das pastas
do projeto (input/work/output) com ações de extrair/excluir, agrupando também
as telas de Extrator, Partições e Super.img.
"""
from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict

import flet as ft

from ui.state import AppState
from ui.theme import (
    ACCENT,
    ERROR,
    MUTED,
    SUCCESS,
    WARNING,
    card,
    chip,
    input_field,
    outlined_button,
    page_title,
    primary_button,
    scroll_column,
    section_title,
)
from ui.views.base_view import BaseView


def _human_size(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return f"{value:.1f} GB"


class FilesExplorerView(BaseView):
    """Explorador de arquivos do projeto ativo."""

    view_key = "explorer"

    def build(self) -> ft.Control:
        t = self.t
        state = self.state
        project = state.current_project

        path_field = input_field(
            t("files.path"),
            value=str(project.dir) if project else str(Path.cwd()),
            expand=True,
        )
        selected: Dict[str, Path] = {}
        selected_text = ft.Text(t("files.select_item"), color=MUTED, size=12)
        listing = ft.Column(spacing=2)
        status = ft.Text("", color=MUTED, size=12, selectable=True)

        def current_dir() -> Path:
            return Path(path_field.value or ".").expanduser()

        def refresh(_=None, path: Path | None = None) -> None:
            if path is not None:
                path_field.value = str(path)
            folder = current_dir()
            listing.controls.clear()
            selected.clear()
            selected_text.value = t("files.select_item")
            if not folder.exists() or not folder.is_dir():
                status.value = t("files.invalid_dir")
                state.safe_update()
                return
            status.value = f"{t('files.inside')}: {folder}"
            entries = sorted(
                folder.iterdir(),
                key=lambda p: (not p.is_dir(), p.name.lower()),
            )
            if not entries:
                listing.controls.append(ft.Text(t("files.empty_folder"), color=MUTED, size=12))
            for entry in entries:
                try:
                    is_dir = entry.is_dir()
                    size = 0 if is_dir else entry.stat().st_size
                    modified = datetime.fromtimestamp(entry.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
                except Exception:
                    is_dir, size, modified = entry.is_dir(), 0, "-"

                def select(_e, p=entry):
                    selected["path"] = p
                    selected_text.value = f"{p.name}  ({'pasta' if p.is_dir() else _human_size(p.stat().st_size if p.exists() else 0)})"
                    state.safe_update()

                def open_entry(_e, p=entry):
                    if p.is_dir():
                        refresh(path=p)
                    else:
                        select(_e, p)

                icon = ft.Icons.FOLDER if is_dir else ft.Icons.INSERT_DRIVE_FILE
                color = ACCENT if is_dir else MUTED
                listing.controls.append(
                    ft.Container(
                        content=ft.Row(
                            [
                                ft.Icon(icon, color=color, size=18),
                                ft.Text(entry.name, expand=True, size=12, tooltip=str(entry)),
                                ft.Text("-" if is_dir else _human_size(size), size=11, color=MUTED, width=90),
                                ft.Text(modified, size=11, color=MUTED, width=130),
                            ],
                            spacing=10,
                        ),
                        padding=ft.Padding.symmetric(horizontal=8, vertical=6),
                        border_radius=8,
                        ink=True,
                        on_click=open_entry if is_dir else select,
                    )
                )
            state.safe_update()

        async def extract_file(_e=None):
            target = selected.get("path")
            if not target or not target.exists():
                state.toast(t("files.select_item"))
                return
            if target.is_dir():
                state.toast(t("files.extract_only_file"))
                return
            picker = state.pickers.get("dir")
            if picker is None:
                state.toast(t("common.picker_unavailable"))
                return
            dest_dir = await picker.get_directory_path(dialog_title=t("files.extract_file"))
            if not dest_dir:
                return
            dest = Path(dest_dir) / target.name
            try:
                shutil.copy2(target, dest)
                state.log_line(f"[OK] {t('files.extracted')}: {dest}")
                state.toast(f"{t('files.extracted')}: {dest}")
            except Exception as exc:
                state.toast(str(exc))

        def delete_selected(_e=None) -> None:
            target = selected.get("path")
            if not target or not target.exists():
                state.toast(t("files.select_item"))
                return
            try:
                if target.is_dir():
                    shutil.rmtree(target)
                else:
                    target.unlink()
                state.log_line(f"[OK] {t('files.deleted')}: {target}")
                state.toast(t("files.deleted"))
                refresh()
            except Exception as exc:
                state.toast(str(exc))

        def up(_e=None) -> None:
            refresh(path=current_dir().parent)

        def go_project_root(_e=None) -> None:
            if project:
                refresh(path=project.dir)
            else:
                state.toast(t("dashboard.no_projects"))

        refresh()

        return scroll_column(
            [
                page_title(t("files.title")),
                card(
                    ft.Column(
                        [
                            ft.Row(
                                [
                                    path_field,
                                    ft.IconButton(ft.Icons.ARROW_UPWARD, on_click=up, tooltip=t("files.up")),
                                    ft.IconButton(ft.Icons.REFRESH, on_click=refresh, tooltip=t("common.refresh")),
                                ],
                                spacing=8,
                                wrap=True,
                            ),
                            ft.Row(
                                [
                                    outlined_button(t("files.project_root"), go_project_root, icon=ft.Icons.FOLDER_OPEN),
                                    primary_button(t("files.extract_file"), extract_file, icon=ft.Icons.FILE_DOWNLOAD),
                                    outlined_button(t("files.delete"), delete_selected, icon=ft.Icons.DELETE_OUTLINE),
                                ],
                                spacing=10,
                                wrap=True,
                            ),
                            selected_text,
                            status,
                            ft.Container(
                                content=ft.Column([listing], scroll=ft.ScrollMode.AUTO),
                                height=360,
                            ),
                        ],
                        spacing=10,
                    )
                ),
            ]
        )


class FilesGroupView(BaseView):
    """Container das sub-abas: Extrator, Partições, Super.img e Explorer."""

    view_key = "files"
    keys = ("extractor", "partitions", "super", "explorer")
    labels = ("extractor", "partitions", "super", "files")
    icons = (
        ft.Icons.FOLDER_ZIP_OUTLINED,
        ft.Icons.STORAGE_OUTLINED,
        ft.Icons.LAYERS_OUTLINED,
        ft.Icons.FOLDER_OPEN,
    )

    def __init__(self, state: AppState, views: Dict[str, BaseView]):
        super().__init__(state)
        self.views = views

    def selected_key(self) -> str:
        key = self.state.current_view
        return key if key in self.keys else self.keys[0]

    def build(self) -> ft.Control:
        selected = self.selected_key()
        nav = []
        for key, label_key, icon in zip(self.keys, self.labels, self.icons):
            nav.append(
                chip(
                    self.t(f"nav.{label_key}"),
                    icon=icon,
                    selected=key == selected,
                    color=ACCENT,
                    on_click=lambda _e, k=key: self.state.navigate(k),
                )
            )
        sub = self.views[selected]
        return ft.Column(
            [
                ft.Row(nav, wrap=True, spacing=8),
                ft.Container(content=sub.build(), expand=True),
            ],
            expand=True,
            spacing=8,
        )

    def on_show(self) -> None:
        view = self.views.get(self.selected_key())
        if view is not None:
            view.on_show()
