"""Dashboard HUD: cards de status e tabela de partições com ações reais.

O funnel continua usando o core: ``Extractor`` para localizar imagens,
``PartitionManager`` para extrair e ``Builder`` para empacotar o ZIP.
"""
from __future__ import annotations

import logging
import shutil
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import flet as ft

from core.config import get_platform_key
from core.props import read_build_prop
from ui.components.cards import quick_action_card
from ui.theme import (
    ACCENT,
    BORDER,
    CARD_ALT,
    ERROR,
    MUTED,
    SUCCESS,
    SURFACE,
    TEXT,
    WARNING,
    card,
    data_grid,
    divider,
    glow_card,
    input_field,
    m3_button_style,
    outlined_button,
    page_title,
    primary_button,
    scroll_column,
    section_title,
    status_badge,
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


def _human_size(num: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if num < 1024:
            return f"{num:.1f} {unit}" if unit != "B" else f"{int(num)} B"
        num /= 1024
    return f"{num:.1f} PB"


def _info_column(rows: List[Tuple[str, str]], label_width: int = 92) -> ft.Column:
    """Coluna de rótulo/valor usada nos cards."""
    return ft.Column(
        [
            ft.Row(
                [
                    ft.Text(label, size=10, color=MUTED, width=label_width),
                    ft.Text(str(value), size=11, color=TEXT, expand=True, selectable=True),
                ],
                spacing=6,
            )
            for label, value in rows
        ],
        spacing=5,
        expand=True,
    )


class DashboardView(BaseView):
    view_key = "dashboard"

    # ---------------- dados ----------------
    def _partitions(self) -> List[Dict[str, object]]:
        """Partições detectadas pelo core no projeto ativo."""
        state = self.state
        project = state.current_project
        if project is None:
            return []
        try:
            found: Dict[str, str] = state.extractor.find_known_partitions(project.work_dir)
        except Exception:
            found = {}
        if not found:
            try:
                for image in state.extractor.list_images(project.work_dir)[:24]:
                    name = Path(image).name
                    for suffix in (".img.lz4", ".img", ".mbn", ".bin"):
                        if name.lower().endswith(suffix):
                            name = name[: -len(suffix)]
                            break
                    found.setdefault(name, image)
            except Exception:
                found = {}

        rows: List[Dict[str, object]] = []
        for name, raw_path in found.items():
            path = str(raw_path)
            try:
                size = Path(path).stat().st_size
            except Exception:
                size = 0
            fs = NA
            try:
                detected = state.partitions.detect_fs(path)
                fs = str(detected).upper() if detected in ("erofs", "ext4", "f2fs") else str(detected or NA)
            except Exception:
                pass
            output = project.work_dir / "extracted" / name
            status = "extracted" if output.exists() else "detected"
            rows.append({"name": name, "path": path, "fs": fs, "size": _human_size(size), "status": status})
        return rows

    def _firmware_info(self, props: Dict[str, str]) -> Tuple[str, str, str, str]:
        """(arquivo, SoC, Android, formato) lidos do projeto e do core."""
        state = self.state
        project = state.current_project
        source = (project.source_file if project else None) or ""
        if not source and project:
            try:
                files = sorted(project.input_dir.iterdir()) if project.input_dir.exists() else []
                source = str(files[0]) if files else ""
            except Exception:
                source = ""
        firmware = Path(source).name if source else NA

        release = _first(props, "ro.build.version.release", "ro.build.version.release_or_codename")
        sdk = _first(props, "ro.build.version.sdk")
        android = release if release == NA else (f"{release} (API {sdk})" if sdk != NA else release)
        soc = _first(props, "ro.board.platform", "ro.hardware", "ro.product.board")
        kind = NA
        if source:
            try:
                kind = str(state.extractor.detect_type(Path(source))).upper()
            except Exception:
                kind = NA
        return firmware, soc, android, kind

    # ---------------- ações do funnel ----------------
    def _extract_partition(self, name: str, path: str, fs: str = "") -> None:
        state = self.state
        project = state.current_project
        if project is None:
            state.toast(self.t("dashboard.no_projects"))
            return
        out_dir = project.work_dir / "extracted" / name
        state.set_status(self.t("dashboard.partition_extracting"))
        state.set_progress(0.1)
        self.state.log_line(f"[..] {self.t('dashboard.partition_extracting')}: {name} -> {out_dir}")
        detected_fs = fs.lower() if fs.lower() in ("erofs", "ext4", "f2fs") else None

        def work():
            return state.partitions.extract_partition(path, str(out_dir), fs=detected_fs)

        def done(res, err):
            state.set_progress(0.0 if err else 1.0)
            if err:
                state.log_line(f"[ERRO] {name}: {err}", logging.ERROR)
                state.toast(str(err))
            else:
                state.log_line(f"[OK] {self.t('dashboard.action.extracted')}: {name}")
                state.toast(f"{self.t('dashboard.action.extracted')}: {name}")
            self.refresh()

        self.run_bg(work, done=done)

    def _clear_partition(self, name: str) -> None:
        state = self.state
        project = state.current_project
        if project is None:
            state.toast(self.t("dashboard.no_projects"))
            return
        target = project.work_dir / "extracted" / name
        try:
            resolved = target.resolve()
            base = (project.work_dir / "extracted").resolve()
            if base not in resolved.parents:
                raise ValueError("Invalid extraction path")
            if target.exists():
                shutil.rmtree(target)
            state.log_line(f"[OK] {self.t('dashboard.action.cleared')}: {name}")
            state.toast(f"{self.t('dashboard.action.cleared')}: {name}")
            self.refresh()
        except Exception as exc:
            state.log_line(str(exc), logging.ERROR)
            state.toast(str(exc))

    def _remove_partition(self, name: str, path: str) -> None:
        state = self.state
        project = state.current_project
        if project is None:
            state.toast(self.t("dashboard.no_projects"))
            return
        try:
            target = Path(path).resolve()
            base = project.work_dir.resolve()
            if base not in target.parents or not target.exists():
                raise ValueError("Partition is outside the active project")
            target.unlink()
            state.log_line(f"[OK] {self.t('dashboard.action.removed')}: {name}")
            state.toast(f"{self.t('dashboard.action.removed')}: {name}")
            self.refresh()
        except Exception as exc:
            state.log_line(str(exc), logging.ERROR)
            state.toast(str(exc))

    def _edit_partition(self, name: str, path: str) -> None:
        self.state.selected_partition = path
        self.state.log_line(f"[..] {self.t('dashboard.action.edit')}: {name}")
        self.state.navigate("partitions")

    def _start_kitchen(self) -> None:
        """Executa o funnel real: imagens detectadas -> Builder -> ZIP."""
        state = self.state
        t = self.t
        project = state.current_project
        if project is None:
            state.toast(t("dashboard.no_projects"))
            return
        images = [str(p.get("path", "")) for p in self._partitions() if p.get("path")]
        if not images:
            state.toast(t("dashboard.action.select_input"))
            state.navigate("extractor")
            return
        output = str(project.output_dir / "IkarioROM-flashable.zip")
        state.set_status(t("dashboard.kitchen_starting"))
        state.set_progress(0.1)
        state.log_line(f"[..] {t('dashboard.kitchen_starting')}: {len(images)} imagens -> {output}")

        def work():
            return state.builder.build_flashable_zip(output, images)

        def done(res, err):
            state.set_progress(0.0 if err else 1.0)
            if err:
                state.log_line(f"[ERRO] {t('dashboard.kitchen_failed')}: {err}", logging.ERROR)
                state.toast(str(err))
                state.set_status(t("dashboard.kitchen_failed"))
            else:
                message = f"{t('dashboard.kitchen_done')}: {res.get('output', output)}"
                state.log_line(f"[OK] {message}")
                state.toast(message)
                state.set_status(t("dashboard.kitchen_done"))
            state.safe_update()

        self.run_bg(work, done=done)

    # ---------------- view ----------------
    def build(self) -> ft.Control:
        t = self.t
        state = self.state
        state.refresh_projects()
        project = state.current_project
        props = _read_props(project)
        partitions = self._partitions()
        ok_count, total_count = state.binary_counts()
        platform = get_platform_key()
        firmware, soc, android, kind = self._firmware_info(props)

        # Espaço livre no disco do projeto (ou diretório home).
        try:
            usage = shutil.disk_usage(str(project.dir) if project else str(Path.home()))
            free = _human_size(usage.free)
        except Exception:
            free = NA

        mods_count = 0
        if project and project.work_dir.exists():
            try:
                mods_count = sum(1 for _ in project.work_dir.rglob("*.bak"))
            except Exception:
                mods_count = 0
        profile = (project.notes if project else "") or t("dashboard.mods_profile_default")

        # ---------------- cards superiores ----------------
        firmware_card = glow_card(
            ft.Column(
                [
                    section_title(t("dashboard.card.firmware")),
                    _info_column(
                        [
                            (t("dashboard.firmware_file"), firmware),
                            (t("dashboard.device.soc"), soc),
                            (t("dashboard.device.android"), android),
                            (t("dashboard.firmware_format"), kind),
                        ]
                    ),
                ],
                spacing=6,
                expand=True,
            ),
            glow=ACCENT,
            width=260,
        )

        mods_card = glow_card(
            ft.Column(
                [
                    section_title(t("dashboard.card.mods")),
                    _info_column(
                        [
                            (t("dashboard.mods_profile"), profile),
                            (t("dashboard.mods_count"), str(mods_count)),
                            (t("dashboard.mods_modules"), f"{t('nav.tweaks')} · {t('nav.patching')}"),
                        ]
                    ),
                ],
                spacing=6,
                expand=True,
            ),
            glow=SUCCESS,
            width=260,
        )

        build_card = glow_card(
            ft.Column(
                [
                    section_title(t("dashboard.card.build")),
                    _info_column(
                        [
                            (t("dashboard.build_format"), "ZIP · TAR"),
                            (t("dashboard.build_images"), str(len(partitions))),
                            (
                                t("dashboard.build_ready"),
                                t("dashboard.build_ready_yes") if partitions else t("dashboard.build_ready_no"),
                            ),
                        ]
                    ),
                    primary_button(t("dashboard.start_kitchen"), self._start_kitchen, icon=ft.Icons.PLAY_ARROW),
                ],
                spacing=8,
                expand=True,
            ),
            glow=ACCENT if partitions else WARNING,
            width=260,
        )

        binaries_ok = ok_count == total_count
        system_card = glow_card(
            ft.Column(
                [
                    section_title(t("dashboard.card.system")),
                    _info_column(
                        [
                            (t("header.platform"), platform),
                            (t("dashboard.free_space"), free),
                            (t("dashboard.binaries_health"), f"{ok_count}/{total_count}"),
                        ]
                    ),
                    status_badge(
                        t("settings.ok") if binaries_ok else t("settings.missing"),
                        SUCCESS if binaries_ok else ERROR,
                    ),
                ],
                spacing=8,
                expand=True,
            ),
            glow=SUCCESS if binaries_ok else ERROR,
            width=260,
        )

        top_row = ft.Row(
            [firmware_card, mods_card, build_card, system_card],
            wrap=True,
            spacing=12,
            run_spacing=12,
        )

        # ---------------- tabela de partições ----------------
        table = data_grid(
            columns=[
                ft.DataColumn(ft.Text(t("dashboard.partition_name"), color=ACCENT)),
                ft.DataColumn(ft.Text(t("dashboard.partition_fs"), color=ACCENT)),
                ft.DataColumn(ft.Text(t("dashboard.partition_size"), color=ACCENT)),
                ft.DataColumn(ft.Text(t("dashboard.partition_status"), color=ACCENT)),
                ft.DataColumn(ft.Text(t("dashboard.partition_actions"), color=ACCENT)),
            ],
            rows=[],
        )

        def make_actions(name: str, path: str, fs: str) -> list[ft.Control]:
            return [
                ft.TextButton(
                    t("dashboard.action.extract"),
                    on_click=lambda _e, n=name, p=path, f=fs: self._extract_partition(n, p, f),
                    style=m3_button_style("text"),
                ),
                ft.TextButton(
                    t("dashboard.action.edit"),
                    on_click=lambda _e, n=name, p=path: self._edit_partition(n, p),
                    style=m3_button_style("text"),
                ),
                ft.TextButton(
                    t("dashboard.action.clear"),
                    on_click=lambda _e, n=name: self._clear_partition(n),
                    style=m3_button_style("text", text_color=ERROR),
                ),
                ft.TextButton(
                    t("dashboard.action.remove"),
                    on_click=lambda _e, n=name, p=path: self._remove_partition(n, p),
                    style=m3_button_style("text", text_color=ERROR),
                ),
            ]

        for part in partitions:
            status = str(part.get("status", "detected"))
            table.rows.append(
                ft.DataRow(
                    cells=[
                        ft.DataCell(ft.Text(str(part.get("name", "-")), color=TEXT, weight=ft.FontWeight.BOLD)),
                        ft.DataCell(ft.Text(str(part.get("fs", NA)), color=MUTED)),
                        ft.DataCell(ft.Text(str(part.get("size", "-")), color=MUTED)),
                        ft.DataCell(
                            ft.Text(
                                t("dashboard.partition_extracted") if status == "extracted" else t("dashboard.partition_detected"),
                                color=SUCCESS if status == "extracted" else ACCENT,
                            )
                        ),
                        ft.DataCell(
                            ft.Row(
                                make_actions(
                                    str(part.get("name", "")),
                                    str(part.get("path", "")),
                                    str(part.get("fs", "")),
                                ),
                                wrap=True,
                                spacing=0,
                            )
                        ),
                    ]
                )
            )

        table_card = card(
            ft.Column(
                [
                    ft.Row(
                        [
                            section_title(t("dashboard.partition_table")),
                            ft.Text(f"{len(partitions)}", size=11, color=MUTED),
                        ],
                        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
                        wrap=True,
                    ),
                    divider(),
                    ft.Container(
                        content=ft.Row(
                            [ft.Column([table], scroll=ft.ScrollMode.AUTO)],
                            scroll=ft.ScrollMode.AUTO,
                            expand=True,
                        ),
                        height=300,
                    ),
                    ft.Text(
                        t("dashboard.partition_hint") if partitions else t("dashboard.action.no_partitions"),
                        size=10,
                        color=MUTED,
                    ),
                ],
                spacing=8,
            )
        )

        # ---------------- área avançada (mantém funcionalidades antigas) ----------------
        name_field = input_field(t("dashboard.new_project"), width=280)
        projects = list(state.projects)

        def create_project(_) -> None:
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

        def delete_project(_) -> None:
            if not project:
                state.toast(t("dashboard.no_projects"))
                return
            try:
                state.delete_project(project.name)
                state.toast(t("dashboard.deleted") + f": {project.name}")
            except Exception as exc:
                state.toast(str(exc))
                state.log_line(str(exc), logging.ERROR)

        def clean_project(_) -> None:
            if not project:
                state.toast(t("dashboard.no_projects"))
                return
            try:
                state.project_manager.clean_project(project.name, keep_input=True)
                state.set_status(t("dashboard.cleaned"))
                state.toast(t("dashboard.cleaned"))
                self.refresh()
            except Exception as exc:
                state.toast(str(exc))
                state.log_line(str(exc), logging.ERROR)

        def refresh(_) -> None:
            state.refresh_projects()
            state.project_changed()
            self.refresh()

        project_rows: list[ft.Control] = []
        for item in projects:
            is_current = project and item.name == project.name
            project_rows.append(
                ft.Container(
                    bgcolor=CARD_ALT if is_current else SURFACE,
                    border=ft.Border.all(1, ACCENT if is_current else BORDER),
                    border_radius=20,
                    padding=12,
                    content=ft.Row(
                        [
                            ft.Row(
                                [
                                    ft.Icon(ft.Icons.FOLDER, color=ACCENT if is_current else MUTED),
                                    ft.Column(
                                        [
                                            ft.Text(item.name, weight=ft.FontWeight.BOLD, size=12),
                                            ft.Text(item.path, size=10, color=MUTED, selectable=True),
                                        ],
                                        spacing=2,
                                        expand=True,
                                    ),
                                ],
                                spacing=8,
                                expand=True,
                            ),
                            ft.TextButton(t("common.open"), on_click=lambda _e, n=item.name: state.select_project(n)),
                        ],
                        wrap=True,
                        spacing=6,
                    ),
                )
            )

        release = _first(props, "ro.build.version.release", "ro.build.version.release_or_codename")
        sdk = _first(props, "ro.build.version.sdk")
        android_full = release if release == NA else (f"{release} (API {sdk})" if sdk != NA else release)
        model = _first(props, "ro.product.model", "ro.product.system.model")
        sku = _first(props, "ro.boot.product.hardware.sku", "ro.product.system.sku")
        model_sku = model if sku == NA or sku == model else f"{model} · {sku}"
        device_rows = [
            (t("dashboard.device.name"), _first(props, "ro.product.name", "ro.product.system.name")),
            (t("dashboard.device.model"), model_sku),
            (t("dashboard.device.manufacturer"), _first(props, "ro.product.manufacturer", "ro.product.system.manufacturer")),
            (t("dashboard.device.codename"), _first(props, "ro.product.device", "ro.product.system.device")),
            (t("dashboard.device.soc"), soc),
            (t("dashboard.device.android"), android_full),
            (t("dashboard.device.security_patch"), _first(props, "ro.build.version.security_patch")),
            (t("dashboard.device.build"), _first(props, "ro.build.display.id", "ro.build.id")),
        ]

        filesystems = set()
        if project:
            for image in state.extractor.list_images(project.work_dir)[:12]:
                try:
                    fs = state.partitions.detect_fs(image)
                    if fs in ("ext4", "f2fs", "erofs"):
                        filesystems.add(fs)
                except Exception:
                    continue
        compression = _first(props, "ro.build.compression", "ro.build.erofs.compression", "ro.build.fsys.comp")
        secure = props.get("ro.secure", "").strip()
        debuggable = props.get("ro.debuggable", "").strip()
        if secure:
            protection = "Enforced" if secure == "1" else "Open"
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

        advanced = ft.ExpansionTile(
            title=section_title(t("dashboard.advanced"), size=16),
            controls=[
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
                                spacing=8,
                            ),
                        ],
                        spacing=8,
                    )
                ),
                card(
                    ft.Column(
                        [
                            section_title(t("dashboard.summary.device")),
                            divider(),
                            ft.Row(
                                [_info_column(device_rows[:4], 110), _info_column(device_rows[4:], 110)],
                                wrap=True,
                                spacing=18,
                            ),
                            divider(),
                            section_title(t("dashboard.summary.kernel")),
                            ft.Row(
                                [_info_column(kernel_rows[:3], 110), _info_column(kernel_rows[3:], 110)],
                                wrap=True,
                                spacing=18,
                            ),
                        ],
                        spacing=8,
                    )
                ),
                card(
                    ft.Column(
                        [
                            section_title(t("dashboard.projects")),
                            divider(),
                            ft.Column(project_rows or [ft.Text(t("dashboard.no_projects"), color=MUTED)], spacing=6),
                            divider(),
                            section_title(t("dashboard.quick_actions")),
                            ft.Row(action_cards, wrap=True, spacing=10),
                        ],
                        spacing=8,
                    )
                ),
            ],
        )

        return scroll_column(
            [
                page_title(t("dashboard.title"), t("dashboard.summary")),
                top_row,
                table_card,
                advanced,
            ]
        )

    def on_show(self) -> None:
        self.state.refresh_projects()
