"""Dashboard moderno (shadcn-like) adaptado ao Flet 1.1.4.

Mantém o fluxo real do core (projetos, extração, build) com tema
dark de camadas, cards de estatística, tabela de partições e console
recolhível.
"""
from __future__ import annotations

import shutil
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import flet as ft

from ui.state import AppState
from ui.theme import MUTED
from ui.views.base_view import BaseView


class AppTheme:
    BG = "#0A0A10"
    SURFACE = "#151522"
    CARD = "#1C1C2E"
    BORDER = "#2A2A3C"
    PRIMARY = "#00D4FF"
    SUCCESS = "#00FF94"
    WARNING = "#FFC107"
    ERROR = "#FF5252"
    TEXT = "#E8E8F0"
    TEXT_SECONDARY = "#9494A8"
    FONT = "Inter, Segoe UI, sans-serif"
    MONO = "Consolas, monospace"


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
    def __init__(self, title: str, value: str, icon, color: str, width: int = 180):
        self._title = title
        self._value = value
        super().__init__(
            bgcolor=AppTheme.CARD,
            border=ft.Border.all(1, AppTheme.BORDER),
            border_radius=12,
            padding=ft.Padding.all(16),
            width=width,
            content=ft.Column(
                [
                    ft.Icon(icon, color=color, size=24),
                    ft.Text(value, color=AppTheme.TEXT, size=19, weight=ft.FontWeight.BOLD, font_family=AppTheme.FONT),
                    ft.Text(title, color=AppTheme.TEXT_SECONDARY, size=11, font_family=AppTheme.FONT),
                ],
                spacing=6,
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
        super().__init__(
            bgcolor=AppTheme.CARD,
            border=ft.Border.all(1, AppTheme.BORDER),
            border_radius=10,
            padding=ft.Padding(12, 10, 12, 10),
            content=ft.Row(
                [
                    ft.Icon(icon, color=color, size=18),
                    ft.Column(
                        [
                            ft.Text(name, color=AppTheme.TEXT, size=13, weight=ft.FontWeight.BOLD, font_family=AppTheme.FONT),
                            ft.Text(
                                f"{fs_type} • {size}" if fs_type else size,
                                color=AppTheme.TEXT_SECONDARY,
                                size=11,
                                font_family=AppTheme.FONT,
                            ),
                        ],
                        spacing=2,
                        expand=True,
                    ),
                    ft.Row(
                        [
                            ft.IconButton(ft.Icons.UNARCHIVE, icon_color=AppTheme.PRIMARY, tooltip="Extrair", on_click=on_extract),
                            ft.IconButton(ft.Icons.EDIT, icon_color=AppTheme.TEXT, tooltip="Editar", on_click=on_edit),
                            ft.IconButton(ft.Icons.DELETE_OUTLINE, icon_color=AppTheme.ERROR, tooltip="Limpar", on_click=on_remove),
                        ],
                        spacing=0,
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
        self.list_view = ft.ListView(auto_scroll=True, height=150, spacing=2)
        self.header_icon = ft.Icon(ft.Icons.KEYBOARD_ARROW_DOWN, color=AppTheme.PRIMARY, size=16)
        self.counter = ft.Text("0", color=AppTheme.TEXT_SECONDARY, size=11)
        button_style = ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=8),
            padding=ft.Padding(10, 6, 10, 6),
        )
        super().__init__(
            bgcolor=AppTheme.SURFACE,
            border=ft.Border.all(1, AppTheme.BORDER),
            border_radius=10,
            padding=10,
            content=ft.Column(
                [
                    ft.Row(
                        [
                            ft.IconButton(ft.Icons.TERMINAL, icon_color=AppTheme.PRIMARY, on_click=self.toggle, tooltip="Expandir/recolher"),
                            ft.Text(self.state.t("modern.console"), color=AppTheme.TEXT, weight=ft.FontWeight.BOLD, size=13),
                            self.counter,
                            self.header_icon,
                        ],
                        spacing=8,
                    ),
                    ft.Container(content=self.list_view, visible=False),
                ],
                spacing=6,
            ),
        )
        self.body = self.content.controls[1]
        state.add_log_listener(self.append)

    def toggle(self, _=None):
        self.expanded = not self.expanded
        self.body.visible = self.expanded
        self.header_icon.name = ft.Icons.KEYBOARD_ARROW_UP if self.expanded else ft.Icons.KEYBOARD_ARROW_DOWN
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
            ft.Text(f"[{stamp}] {prefix} {line}", color=color, size=11, font_family=AppTheme.MONO, selectable=True)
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
        self.progress_label = ft.Text("0%", color=AppTheme.PRIMARY, size=12, weight=ft.FontWeight.BOLD)
        self.progress_bar = ft.ProgressBar(
            value=0.0,
            bar_height=8,
            color=AppTheme.PRIMARY,
            bgcolor=AppTheme.SURFACE,
            border_radius=4,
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
                    bgcolor=AppTheme.SURFACE,
                    border=ft.Border.all(1, AppTheme.BORDER),
                    border_radius=10,
                    padding=14,
                    content=ft.Text(self.state.t("modern.no_images"), color=AppTheme.TEXT_SECONDARY, size=12),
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
        self._refresh_stats()
        self._refresh_partitions()

        button_style = ft.ButtonStyle(
            shape=ft.RoundedRectangleBorder(radius=10),
            padding=ft.Padding(16, 12, 16, 12),
        )
        header = ft.Row(
            [
                ft.Row(
                    [
                        ft.Icon(ft.Icons.SPACE_DASHBOARD, color=AppTheme.PRIMARY, size=26),
                        ft.Text(self.state.t("nav.dashboard"), color=AppTheme.TEXT, size=24, weight=ft.FontWeight.BOLD, font_family=AppTheme.FONT),
                        ft.Text(f"v{self.state.i18n.locale}", color=AppTheme.TEXT_SECONDARY, size=11, visible=False),
                    ],
                    spacing=10,
                ),
                ft.Row(
                    [
                        ft.IconButton(ft.Icons.NOTIFICATIONS_NONE, icon_color=AppTheme.TEXT_SECONDARY, on_click=lambda _: self.console.toggle()),
                        ft.IconButton(ft.Icons.SETTINGS_OUTLINED, icon_color=AppTheme.TEXT_SECONDARY, on_click=lambda _: self.state.navigate("settings")),
                    ],
                    spacing=0,
                ),
            ],
            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        )

        return ft.Column(
            [
                header,
                ft.Row(
                    [self.stat_status, self.stat_firmware, self.stat_partitions, self.stat_free],
                    spacing=14,
                    wrap=True,
                ),
                ft.Text(self.state.t("modern.firmware_partitions"), color=AppTheme.TEXT, size=16, weight=ft.FontWeight.BOLD, font_family=AppTheme.FONT),
                ft.Container(
                    bgcolor=AppTheme.SURFACE,
                    border=ft.Border.all(1, AppTheme.BORDER),
                    border_radius=12,
                    padding=12,
                    content=self.partitions_column,
                ),
                ft.Column(
                    [
                        ft.Row(
                            [
                                ft.Text(self.state.t("modern.progress"), color=AppTheme.TEXT_SECONDARY, size=12),
                                self.progress_label,
                            ],
                            alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        ),
                        self.progress_bar,
                    ],
                    spacing=4,
                ),
                ft.Row(
                    [
                        ft.Button(self.state.t("modern.load_firmware"), icon=ft.Icons.FOLDER_OPEN, bgcolor=AppTheme.CARD, color=AppTheme.TEXT, style=button_style, on_click=self._load_firmware),
                        ft.Button(self.state.t("modern.start_process"), icon=ft.Icons.PLAY_ARROW, bgcolor=AppTheme.PRIMARY, color="#001018", style=button_style, on_click=self._start_process),
                        ft.Button(self.state.t("modern.save_project"), icon=ft.Icons.SAVE, bgcolor=AppTheme.CARD, color=AppTheme.TEXT, style=button_style, on_click=self._save_project),
                        ft.Button(self.state.t("common.clean"), icon=ft.Icons.CLEANING_SERVICES, bgcolor=AppTheme.SURFACE, color=AppTheme.TEXT_SECONDARY, style=button_style, on_click=self._clean_project),
                    ],
                    spacing=10,
                    wrap=True,
                ),
                self.console,
            ],
            spacing=14,
            scroll=ft.ScrollMode.AUTO,
            expand=True,
        )

    def on_show(self) -> None:
        self._refresh_stats()
        self._refresh_partitions()
        self.state.set_progress(self.progress_bar.value or 0.0)
        self._safe_update()
