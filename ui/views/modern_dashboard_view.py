"""Dashboard Material 3 Expressive adaptado ao Flet 1.1.4.

Mantém o fluxo real do core (projetos, extração, build) com containers
tonais, cards de estatística, partições e console recolhível.
"""
from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import flet as ft

from ui.state import AppState
from ui.theme import (
    BG as M3_BG,
    BORDER as M3_BORDER,
    ERROR as M3_ERROR,
    FONT as M3_FONT,
    MONO as M3_MONO,
    PRIMARY as M3_PRIMARY,
    PRIMARY_CONTAINER as M3_PRIMARY_CONTAINER,
    RADIUS_CARD as M3_RADIUS_CARD,
    RADIUS_PILL as M3_RADIUS_PILL,
    SUCCESS as M3_SUCCESS,
    SURFACE as M3_SURFACE,
    SURFACE_CONTAINER_HIGH as M3_CARD,
    SURFACE_CONTAINER_LOW,
    MUTED,
    TEXT as M3_TEXT,
    WARNING as M3_WARNING,
    m3_button_style,
    m3_card,
    section_header,
    status_badge,
    tonal_icon_box,
)
from ui.views.base_view import BaseView


class AppTheme:
    """Aliases M3 Expressive (compatíveis com o código antigo do dashboard)."""

    BG = M3_BG
    SURFACE = M3_SURFACE
    CARD = M3_CARD
    BORDER = M3_BORDER
    PRIMARY = M3_PRIMARY
    PRIMARY_CONTAINER = M3_PRIMARY_CONTAINER
    SUCCESS = M3_SUCCESS
    WARNING = M3_WARNING
    ERROR = M3_ERROR
    TEXT = M3_TEXT
    TEXT_SECONDARY = MUTED
    FONT = M3_FONT
    MONO = M3_MONO
    RADIUS_CARD = M3_RADIUS_CARD
    RADIUS_PILL = M3_RADIUS_PILL


def _human_size(num_bytes: int) -> str:
    value = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.1f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return f"{value:.1f} TB"


def _level(line: str) -> str:
    upper = line.upper()
    if "| ERROR" in upper or "ERRO" in upper or "FAILED" in upper:
        return "error"
    if "| WARN" in upper or "AVISO" in upper:
        return "warning"
    if "OK" in upper or "SUCESSO" in upper or "CONCLUÍDO" in upper or "CONCLUIDO" in upper:
        return "success"
    return "info"


class StatCard(ft.Container):
    def __init__(self, title: str, value: str, icon, color: str, width: int | None = None):
        self._title = title
        self._value = value
        super().__init__(
            bgcolor=AppTheme.CARD,
            border=ft.Border.all(1, AppTheme.BORDER),
            border_radius=AppTheme.RADIUS_CARD,
            padding=ft.Padding.all(20),
            width=width,
            animate_scale=180,
            content=ft.Column(
                [
                    tonal_icon_box(icon, color=color, size=48, icon_size=24),
                    ft.Text(
                        value,
                        color=AppTheme.TEXT,
                        size=27,
                        weight=ft.FontWeight.BOLD,
                        font_family=AppTheme.FONT,
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                    ft.Text(
                        title.upper(),
                        color=AppTheme.TEXT_SECONDARY,
                        size=11,
                        font_family=AppTheme.FONT,
                        max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS,
                    ),
                ],
                spacing=10,
                tight=True,
            ),
        )

    def update_values(self, value: str, title: Optional[str] = None) -> None:
        col = self.content
        if len(col.controls) > 1 and isinstance(col.controls[1], ft.Text):
            col.controls[1].value = value
        if title is not None and len(col.controls) > 2 and isinstance(col.controls[2], ft.Text):
            col.controls[2].value = title


class PartitionCard(ft.Container):
    def __init__(
        self,
        name: str,
        size: str,
        fs_type: str = "",
        loaded: bool = True,
        on_extract=None,
        on_edit=None,
        on_remove=None,
    ):
        self.path = ""
        icon = ft.Icons.CHECK_CIRCLE if loaded else ft.Icons.RADIO_BUTTON_UNCHECKED
        color = AppTheme.SUCCESS if loaded else AppTheme.TEXT_SECONDARY
        def pill_button(pill_icon, pill_color, tooltip, handler):
            return ft.Container(
                width=38,
                height=38,
                bgcolor=SURFACE_CONTAINER_LOW,
                border=ft.Border.all(1, AppTheme.BORDER),
                border_radius=AppTheme.RADIUS_PILL,
                content=ft.IconButton(
                    pill_icon,
                    icon_color=pill_color,
                    tooltip=tooltip,
                    on_click=handler,
                ),
                animate_scale=140,
            )

        super().__init__(
            bgcolor=AppTheme.CARD,
            border=ft.Border.all(1, AppTheme.BORDER),
            border_radius=24,
            padding=ft.Padding.symmetric(horizontal=16, vertical=12),
            animate_scale=160,
            content=ft.Row(
                [
                    tonal_icon_box(icon, color=color, size=42, icon_size=21),
                    ft.Column(
                        [
                            ft.Text(
                                name,
                                color=AppTheme.TEXT,
                                size=15,
                                weight=ft.FontWeight.BOLD,
                                font_family=AppTheme.FONT,
                            ),
                            ft.Text(
                                f"{fs_type} • {size}" if fs_type else size,
                                color=AppTheme.TEXT_SECONDARY,
                                size=12,
                                font_family=AppTheme.FONT,
                            ),
                        ],
                        spacing=3,
                        expand=True,
                    ),
                    ft.Row(
                        [
                            pill_button(
                                ft.Icons.UNARCHIVE,
                                AppTheme.PRIMARY,
                                "Extrair",
                                on_extract,
                            ),
                            pill_button(
                                ft.Icons.EDIT, AppTheme.TEXT, "Editar", on_edit
                            ),
                            pill_button(
                                ft.Icons.DELETE_OUTLINE,
                                AppTheme.ERROR,
                                "Limpar",
                                on_remove,
                            ),
                        ],
                        spacing=6,
                        tight=True,
                    ),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
        )


class MiniConsole(ft.Container):
    """Console recolhível com as cores do novo tema."""

    def __init__(self, state: AppState):
        self.state = state
        self.expanded = False
        self.list_view = ft.ListView(auto_scroll=True, height=150, spacing=3)
        self.header_icon = ft.Icon(ft.Icons.EXPAND_MORE, color=AppTheme.PRIMARY, size=20)
        self.counter = ft.Text("0", color=AppTheme.TEXT_SECONDARY, size=11)
        super().__init__(
            bgcolor=AppTheme.CARD,
            border=ft.Border.all(1, AppTheme.BORDER),
            border_radius=AppTheme.RADIUS_CARD,
            padding=16,
            animate_opacity=180,
            content=ft.Column(
                [
                    ft.Row(
                        [
                            tonal_icon_box(
                                ft.Icons.TERMINAL,
                                color=AppTheme.PRIMARY,
                                size=38,
                                icon_size=19,
                            ),
                            ft.Text(
                                self.state.t("modern.console"),
                                color=AppTheme.TEXT,
                                weight=ft.FontWeight.BOLD,
                                size=18,
                            ),
                            status_badge(self.state.t("m3.live"), AppTheme.SUCCESS),
                            self.counter,
                            ft.IconButton(
                                ft.Icons.EXPAND_MORE,
                                icon_color=AppTheme.PRIMARY,
                                on_click=self.toggle,
                                tooltip=self.state.t("m3.expand_console"),
                            ),
                            self.header_icon,
                        ],
                        spacing=8,
                        wrap=True,
                        vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    ),
                    ft.Container(content=self.list_view, visible=False),
                ],
                spacing=10,
            ),
        )
        self.body = self.content.controls[1]
        state.add_log_listener(self.append)

    def toggle(self, _=None):
        self.expanded = not self.expanded
        self.body.visible = self.expanded
        self.header_icon.name = ft.Icons.EXPAND_LESS if self.expanded else ft.Icons.EXPAND_MORE
        self._safe_update()

    def append(self, line: str):
        level = _level(line)
        color = {
            "info": AppTheme.TEXT,
            "success": AppTheme.SUCCESS,
            "warning": AppTheme.WARNING,
            "error": AppTheme.ERROR,
        }[level]
        prefix = {"info": "•", "success": "✓", "warning": "!", "error": "x"}[level]
        stamp = datetime.now().strftime("%H:%M:%S")
        self.list_view.controls.append(
            ft.Text(f"[{stamp}] {prefix} {line}", color=color, size=12, font_family=AppTheme.MONO, selectable=True)
        )
        if len(self.list_view.controls) > 800:
            del self.list_view.controls[:200]
        self.counter.value = str(len(self.list_view.controls))
        self._safe_update()

    def _safe_update(self):
        try:
            self.state.page.update()
        except Exception:
            pass


class ModernDashboardView(BaseView):
    view_key = "dashboard"

    def __init__(self, state: AppState):
        super().__init__(state)
        self.console = MiniConsole(state)
        self.stat_status: Optional[StatCard] = None
        self.stat_firmware: Optional[StatCard] = None
        self.stat_partitions: Optional[StatCard] = None
        self.stat_free: Optional[StatCard] = None
        self.partitions_column = ft.Column(spacing=6)
        self.progress_label = ft.Text("0%", color=AppTheme.PRIMARY, size=18, weight=ft.FontWeight.BOLD)
        self.progress_bar = ft.ProgressBar(
            value=0.0,
            bar_height=10,
            color=AppTheme.PRIMARY,
            bgcolor=AppTheme.CARD,
            border_radius=AppTheme.RADIUS_PILL,
            expand=True,
        )

    # ---------------- dados ----------------
    def _project_images(self) -> List[Path]:
        project = self.state.current_project
        if not project:
            return []
        found: Dict[str, Path] = {}
        for folder in (project.dir, project.input_dir, project.work_dir):
            if not folder.exists():
                continue
            for img in sorted(folder.glob("*.img")):
                found.setdefault(img.name.lower(), img)
            for img in sorted(folder.rglob("*.img")):
                found.setdefault(img.name.lower(), img)
        return list(found.values())

    def _refresh_stats(self) -> None:
        project = self.state.current_project
        images = self._project_images()
        count = len(images)
        total = sum(p.stat().st_size for p in images)
        self.stat_status.update_values(self.state.t("modern.ready") if project else self.state.t("modern.no_project"))
        self.stat_firmware.update_values(_human_size(total) if total else "—")
        self.stat_partitions.update_values(f"{count}")
        try:
            free = shutil.disk_usage(Path.home()).free
        except Exception:
            free = 0
        self.stat_free.update_values(_human_size(free) if free else "—")

    def _refresh_partitions(self) -> None:
        self.partitions_column.controls.clear()
        images = self._project_images()
        if not images:
            self.partitions_column.controls.append(
                ft.Container(
                    bgcolor=SURFACE_CONTAINER_LOW,
                    border=ft.Border.all(1, AppTheme.BORDER),
                    border_radius=AppTheme.RADIUS_CARD,
                    padding=20,
                    content=ft.Row(
                        [
                            tonal_icon_box(
                                ft.Icons.FOLDER_OPEN,
                                color=AppTheme.PRIMARY,
                                size=44,
                                icon_size=22,
                            ),
                            ft.Text(
                                self.state.t("modern.no_images"),
                                color=AppTheme.TEXT_SECONDARY,
                                size=13,
                            ),
                        ],
                        spacing=12,
                    ),
                )
            )
        for img in images:
            try:
                fs = self.state.partitions.detect_fs(img)
            except Exception:
                fs = "unknown"
            card = PartitionCard(
                name=img.name,
                size=_human_size(img.stat().st_size),
                fs_type=fs.upper() if fs != "unknown" else "?",
                loaded=True,
                on_extract=self._make_extract(img),
                on_edit=lambda _e: self.state.navigate("partitions"),
                on_remove=self._make_remove(img),
            )
            card.path = str(img)
            self.partitions_column.controls.append(card)

    def _make_extract(self, img: Path):
        def _handler(_=None):
            project = self.state.current_project
            if not project:
                self.state.toast("Crie ou selecione um projeto primeiro.")
                return
            out = project.work_dir / img.stem
            self.progress_bar.value = 0.1
            self.progress_label.value = "10%"
            self.state.log_line(f"Extraindo {img.name} -> {out}")
            self.run_bg(
                lambda: self.state.partitions.extract_partition(img, out),
                done=lambda r, e: self._extract_done(r, e, img),
            )

        return _handler

    def _extract_done(self, result, error, img: Path) -> None:
        self.progress_bar.value = 1.0 if not error else 0.0
        self.progress_label.value = "100%" if not error else "0%"
        if error:
            self.state.log_line(f"Falha ao extrair {img.name}: {error}", 40)
            self.state.toast(str(error))
        else:
            self.state.log_line(f"[OK] {img.name} extraída em {result.get('output')}")
            self.state.toast(f"{img.name} extraída.")
        self._safe_update()

    def _make_remove(self, img: Path):
        def _handler(_=None):
            project = self.state.current_project
            if not project:
                return
            target = project.work_dir / img.stem
            backup_dir = project.backup_dir
            if target.exists():
                backup_dir.mkdir(parents=True, exist_ok=True)
                dest = backup_dir / img.stem
                if dest.exists():
                    shutil.rmtree(dest)
                shutil.move(str(target), str(dest))
                self.state.log_line(f"[OK] {img.stem} movido para backup")
                self._refresh_partitions()
                self._safe_update()
            else:
                self.state.toast("Pasta extraída não encontrada.")

        return _handler

    # ---------------- ações ----------------
    async def _load_firmware(self, _=None):
        project = self.state.current_project
        if not project:
            self.state.toast("Crie ou selecione um projeto primeiro.")
            return
        path = await self.pick_file()
        if not path:
            return
        try:
            self.state.project_manager.import_input(project.name, path)
        except Exception as exc:
            self.state.toast(str(exc))
            return
        self.state.log_line(f"[OK] Firmware carregado: {path}")
        self._refresh_stats()
        self._refresh_partitions()
        self._safe_update()

    def _start_process(self, _=None):
        project = self.state.current_project
        if not project:
            self.state.toast("Crie ou selecione um projeto primeiro.")
            return
        images = [str(p) for p in self._project_images()]
        if not images:
            self.state.toast("Nenhuma imagem para empacotar.")
            return
        out = project.output_dir / "IkarioROM-flashable.zip"
        self.progress_bar.value = 0.2
        self.progress_label.value = "20%"
        self.state.log_line(f"Gerando pacote flashável: {out}")
        self.run_bg(
            lambda: self.state.builder.build_flashable_zip(out, images),
            done=self._build_done,
        )

    def _build_done(self, result, error):
        self.progress_bar.value = 1.0 if not error else 0.0
        self.progress_label.value = "100%" if not error else "0%"
        if error:
            self.state.log_line(f"Falha no build: {error}", 40)
            self.state.toast(str(error))
        else:
            self.state.log_line(f"[OK] ROM flashável gerada: {result.get('output')}")
            self.state.toast("ROM flashável gerada.")
        self._safe_update()

    def _save_project(self, _=None):
        project = self.state.current_project
        if not project:
            return
        self.state.project_manager.save_project(project)
        self.state.log_line(f"[OK] Projeto salvo: {project.name}")
        self.state.toast("Projeto salvo.")

    def _clean_project(self, _=None):
        project = self.state.current_project
        if not project:
            return
        self.state.project_manager.clean_project(project.name, keep_input=True)
        self.state.log_line(f"[OK] Work/output limpos: {project.name}")
        self._refresh_stats()
        self._refresh_partitions()
        self._safe_update()

    def _safe_update(self):
        try:
            self.state.page.update()
        except Exception:
            pass

    # ---------------- build ----------------
    def build(self) -> ft.Control:
        self.stat_status = StatCard(self.state.t("modern.status"), self.state.t("modern.ready"), ft.Icons.CHECK_CIRCLE, AppTheme.SUCCESS)
        self.stat_firmware = StatCard(self.state.t("modern.firmware"), "—", ft.Icons.STORAGE, AppTheme.PRIMARY)
        self.stat_partitions = StatCard(self.state.t("modern.partitions"), "0", ft.Icons.LAYERS, AppTheme.WARNING)
        self.stat_free = StatCard(self.state.t("modern.free"), "—", ft.Icons.FOLDER_OPEN, AppTheme.TEXT)
        for _card, _col in (
            (self.stat_status, {"xs": 12, "sm": 6, "md": 3}),
            (self.stat_firmware, {"xs": 12, "sm": 6, "md": 3}),
            (self.stat_partitions, {"xs": 12, "sm": 6, "md": 3}),
            (self.stat_free, {"xs": 12, "sm": 6, "md": 3}),
        ):
            _card.col = _col
        self._refresh_stats()
        self._refresh_partitions()

        header = ft.Row(
            [
                section_header(
                    self.state.t("nav.dashboard"),
                    subtitle=self.state.t("dashboard.summary"),
                    icon=ft.Icons.SPACE_DASHBOARD,
                    color=AppTheme.PRIMARY,
                    size=32,
                ),
                status_badge(self.state.i18n.locale.upper(), AppTheme.PRIMARY),
                ft.Row(
                    [
                        ft.IconButton(
                            ft.Icons.NOTIFICATIONS_NONE,
                            icon_color=AppTheme.TEXT_SECONDARY,
                            on_click=lambda _: self.console.toggle(),
                            tooltip=self.state.t("modern.console"),
                        ),
                        ft.IconButton(
                            ft.Icons.SETTINGS_OUTLINED,
                            icon_color=AppTheme.TEXT_SECONDARY,
                            on_click=lambda _: self.state.navigate("settings"),
                        ),
                    ],
                    spacing=4,
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
            wrap=True,
        )

        return ft.Column(
            [
                header,
                ft.ResponsiveRow(
                    [
                        self.stat_status,
                        self.stat_firmware,
                        self.stat_partitions,
                        self.stat_free,
                    ],
                    spacing=12,
                    run_spacing=12,
                ),
                section_header(
                    self.state.t("modern.firmware_partitions"),
                    icon=ft.Icons.LAYERS,
                    color=AppTheme.PRIMARY,
                    size=24,
                ),
                m3_card(self.partitions_column, padding=18, radius=28),
                m3_card(
                    ft.Column(
                        [
                            ft.Row(
                                [
                                    ft.Text(
                                        self.state.t("modern.progress"),
                                        color=AppTheme.TEXT_SECONDARY,
                                        size=14,
                                    ),
                                    self.progress_label,
                                ],
                                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                            ),
                            self.progress_bar,
                        ],
                        spacing=10,
                    ),
                    padding=20,
                    radius=24,
                ),
                ft.Row(
                    [
                        ft.Button(
                            self.state.t("modern.load_firmware"),
                            icon=ft.Icons.FOLDER_OPEN,
                            style=m3_button_style("tonal"),
                            on_click=self._load_firmware,
                        ),
                        ft.Button(
                            self.state.t("modern.start_process"),
                            icon=ft.Icons.PLAY_ARROW,
                            style=m3_button_style("filled"),
                            on_click=self._start_process,
                        ),
                        ft.Button(
                            self.state.t("modern.save_project"),
                            icon=ft.Icons.SAVE,
                            style=m3_button_style("tonal"),
                            on_click=self._save_project,
                        ),
                        ft.Button(
                            self.state.t("common.clean"),
                            icon=ft.Icons.CLEANING_SERVICES,
                            style=m3_button_style("outlined", text_color=AppTheme.TEXT_SECONDARY),
                            on_click=self._clean_project,
                        ),
                        ft.Button(
                            self.state.t("super.extract_images"),
                            icon=ft.Icons.UNARCHIVE,
                            style=m3_button_style("tonal"),
                            on_click=lambda _: self.state.navigate("super"),
                        ),
                        ft.Button(
                            self.state.t("super.repack_now"),
                            icon=ft.Icons.BUILD,
                            style=m3_button_style("outlined"),
                            on_click=lambda _: self.state.navigate("super"),
                        ),
                    ],
                    spacing=10,
                    wrap=True,
                ),
                self.console,
            ],
            spacing=18,
            scroll=ft.ScrollMode.AUTO,
            expand=True,
        )

    def on_show(self) -> None:
        self._refresh_stats()
        self._refresh_partitions()
        self.state.set_progress(self.progress_bar.value or 0.0)
        self._safe_update()
