"""Views de partições e do super.img dinâmico."""
from __future__ import annotations

from pathlib import Path
from typing import Dict

import flet as ft

from ui.theme import ACCENT, MUTED, card, divider, input_field, outlined_button, page_title, primary_button, scroll_column, section_title
from ui.views.base_view import BaseView


class PartitionsView(BaseView):
    view_key = "partitions"

    def build(self) -> ft.Control:
        t = self.t
        state = self.state
        project = state.current_project

        image = input_field(t("partitions.image"), expand=True)
        out_dir = input_field(
            t("partitions.output_dir"),
            value=str(project.work_dir / "extracted") if project else "",
            expand=True,
        )
        fs = ft.Dropdown(
            label=t("partitions.fs"),
            width=190,
            value="erofs",
            options=[ft.dropdown.Option(x) for x in ("erofs", "ext4", "f2fs")],
        )
        source_dir = input_field(t("partitions.source_dir"), expand=True)
        out_img = input_field(t("partitions.output_image"), expand=True)
        status = ft.Text("", size=12, color=MUTED, selectable=True)

        def on_image(path: str):
            image.value = path
            try:
                detected = state.partitions.detect_fs(path)
                if detected in ("erofs", "ext4", "f2fs"):
                    fs.value = detected
            except Exception as exc:
                status.value = str(exc)
            state.safe_update()

        def extract(_):
            if not image.value or not out_dir.value:
                state.toast(t("partitions.required"))
                return
            state.set_status(t("partitions.extracting"))
            state.set_progress(0.1)

            def work():
                return state.partitions.extract_partition(image.value, out_dir.value, fs=fs.value or "erofs")

            def done(res, err):
                state.set_progress(1.0 if res else 0.0)
                if err:
                    state.toast(str(err))
                    status.value = str(err)
                else:
                    status.value = f"{t('partitions.extract_done')}: {res.get('output', out_dir.value)}"
                    state.set_status(t("partitions.extract_done"))
                    state.toast(t("partitions.extract_done"))
                state.safe_update()

            self.run_bg(work, done=done)

        def repack(_):
            if not source_dir.value or not out_img.value:
                state.toast(t("partitions.required_repack"))
                return
            state.set_status(t("partitions.repacking"))
            label = Path(source_dir.value).name

            def work():
                return state.partitions.repack_partition(
                    source_dir.value, out_img.value, fs=fs.value or "erofs", label=label
                )

            def done(res, err):
                if err:
                    state.toast(str(err))
                    status.value = str(err)
                else:
                    status.value = f"{t('partitions.repack_done')}: {res.get('output', out_img.value)}"
                    state.set_status(t("partitions.repack_done"))
                    state.toast(t("partitions.repack_done"))
                state.safe_update()

            self.run_bg(work, done=done)

        def repack_super(_):
            images_field = input_field(t("partitions.super_images"), multiline=True, min_lines=4, max_lines=6)
            super_out = input_field(
                t("partitions.super_output"),
                value=str(project.output_dir / "super.new.img") if project else "",
                expand=True,
            )
            # Painel dinâmico: monta a ação com os valores atuais dos campos.
            def do_work():
                images = {}
                for line in (images_field.value or "").splitlines():
                    if "=" not in line:
                        continue
                    name, path = line.split("=", 1)
                    if name.strip() and path.strip():
                        images[name.strip()] = path.strip()
                if not images:
                    raise ValueError(t("partitions.super_images_hint"))
                return state.partitions.repack_super(images, super_out)

            def do_click(_e):
                state.set_status(t("partitions.super_repacking"))
                self.run_bg(do_work, done=lambda res, err: (
                    state.toast(str(err)) if err else state.toast(t("partitions.repack_done"))
                ))

            # Campos são exibidos em um cartão separado, reconstruído abaixo.
            super_card = card(
                ft.Column(
                    [
                        images_field,
                        super_out,
                        primary_button(t("partitions.super_repack"), do_click, icon=ft.Icons.BUILD),
                    ],
                    spacing=10,
                )
            )
            # Anexa ao fim da coluna principal.
            controls.append(super_card)
            state.safe_update()

        controls: list[ft.Control] = [
            page_title(t("partitions.title")),
            card(
                ft.Column(
                    [
                        section_title(t("partitions.extract")),
                        ft.Row(
                            [image, ft.IconButton(ft.Icons.FOLDER_OPEN, on_click=self.browse_file(image, callback=on_image), tooltip=t("common.browse"))],
                            wrap=True,
                            spacing=8,
                        ),
                        out_dir,
                        ft.Row(
                            [fs, primary_button(t("partitions.extract"), extract, icon=ft.Icons.UNARCHIVE)],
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
                        section_title(t("partitions.repack")),
                        ft.Row(
                            [source_dir, ft.IconButton(ft.Icons.FOLDER, on_click=self.browse_dir(source_dir), tooltip=t("common.browse"))],
                            wrap=True,
                            spacing=8,
                        ),
                        out_img,
                        primary_button(t("partitions.repack"), repack, icon=ft.Icons.BUILD),
                    ],
                    spacing=10,
                )
            ),
            card(
                ft.Column(
                    [
                        section_title(t("partitions.super_section")),
                        divider(),
                        ft.Text(t("partitions.super_hint"), size=12, color=MUTED),
                        outlined_button(t("partitions.super_repack"), repack_super, icon=ft.Icons.ADD),
                    ],
                    spacing=10,
                )
            ),
            ft.Container(content=status, padding=ft.Padding.symmetric(horizontal=4)),
        ]
        return scroll_column(controls)


class SuperView(BaseView):
    """Fluxo completo de super.img: inspecionar -> extrair imagens -> compactar."""

    view_key = "super"

    def build(self) -> ft.Control:
        t = self.t
        state = self.state
        project = state.current_project
        inspection: Dict[str, object] = {}

        super_img = input_field(t("super.image"), expand=True)
        out_dir = input_field(
            t("super.extract_output"),
            value=str(project.work_dir / "super_extracted") if project else "",
            expand=True,
        )
        out_img = input_field(
            t("super.output"),
            value=str(project.output_dir / "super.new.img") if project else "",
            expand=True,
        )
        device_size = input_field(t("super.device_size"), width=260)
        group_name = input_field(t("super.group"), value="main", width=200)
        info = ft.Text(t("super.hint"), color=MUTED, size=12, selectable=True)
        groups_text = ft.Text("", color=MUTED, size=12, selectable=True)
        result = ft.Text("", color=MUTED, size=12, selectable=True)
        progress_label = ft.Text("0%", color=ACCENT, size=12, weight=ft.FontWeight.BOLD)
        progress_bar = ft.ProgressBar(value=0.0, color=ACCENT, bgcolor="#24242E", bar_height=8)
        extracted_col = ft.Column(spacing=4)
        image_checks: list[ft.Checkbox] = []
        table = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text(t("super.partition"))),
                ft.DataColumn(ft.Text(t("super.group_col"))),
                ft.DataColumn(ft.Text(t("super.size"))),
                ft.DataColumn(ft.Text(t("super.readonly"))),
            ],
            rows=[],
        )

        def set_progress(value: float) -> None:
            progress_bar.value = max(0.0, min(1.0, value))
            progress_label.value = f"{int(progress_bar.value * 100)}%"
            state.set_progress(progress_bar.value)

        def inspect(_):
            if not super_img.value:
                state.toast(t("super.required"))
                return
            state.set_status(t("super.inspecting"))
            set_progress(0.2)

            def work():
                return state.super_manager.inspect(super_img.value)

            def done(res, err):
                set_progress(1.0 if res else 0.0)
                if err:
                    state.toast(str(err))
                    state.log_line(f"[ERRO] {err}", 40)
                    return
                inspection.clear()
                inspection.update(res or {})
                table.rows.clear()
                for part in res.get("partitions", []):
                    size = part.get("size") or 0
                    table.rows.append(
                        ft.DataRow(cells=[
                            ft.DataCell(ft.Text(str(part.get("name", "")))),
                            ft.DataCell(ft.Text(str(part.get("group", "")))),
                            ft.DataCell(ft.Text(f"{size} ({int(size) / 1024 / 1024:.1f} MB)" if size else "-")),
                            ft.DataCell(ft.Text(str(part.get("readonly", "")))),
                        ])
                    )
                groups = res.get("groups", [])
                groups_text.value = "\n".join(
                    f"{g.get('name')}: max={g.get('maximum_size')} flags={g.get('flags')}" for g in groups
                ) or t("super.no_groups")
                if groups and groups[0].get("name"):
                    group_name.value = str(groups[0]["name"])
                size = res.get("size") or 0
                if size:
                    device_size.value = str(size)
                used = res.get("used") or 0
                free = res.get("free_estimate")
                line = f"{t('super.image')}: {res.get('image', '')} | {t('super.size')}: {size}"
                if free is not None:
                    line += f" | {t('super.used')}: {used} | {t('super.free')}: {free}"
                if res.get("error"):
                    line += f" | {t('common.warning')}: {res['error']}"
                info.value = line
                state.set_status(t("super.inspect_done"))
                state.safe_update()

            self.run_bg(work, done=done)

        def extract_images(_):
            if not super_img.value:
                state.toast(t("super.required"))
                return
            if not out_dir.value:
                state.toast(t("super.extract_output_required"))
                return
            state.set_status(t("super.extracting_images"))
            set_progress(0.1)
            state.log_line(f"[..] Extraindo imagens de {super_img.value} -> {out_dir.value}")

            def work():
                return state.extractor.extract(super_img.value, out_dir.value)

            def done(res, err):
                set_progress(1.0 if res else 0.0)
                if err:
                    state.toast(str(err))
                    state.log_line(f"[ERRO] {err}", 40)
                    result.value = str(err)
                    return
                extracted_col.controls.clear()
                image_checks.clear()
                folder = Path(out_dir.value)
                images = sorted(folder.rglob("*.img"))
                for img in images:
                    try:
                        size = img.stat().st_size
                    except Exception:
                        size = 0
                    cb = ft.Checkbox(
                        label=f"{img.name}  ({size / 1024 / 1024:.1f} MB)",
                        value=True,
                        data=str(img),
                    )
                    image_checks.append(cb)
                    extracted_col.controls.append(cb)
                if not image_checks:
                    extracted_col.controls.append(ft.Text(t("super.no_extracted"), color=MUTED, size=12))
                result.value = f"{t('super.extracted_done')}: {len(images)}"
                state.log_line(f"[OK] {len(images)} imagens extraídas em {folder}")
                state.set_status(t("super.extracted_done"))
                state.safe_update()

            self.run_bg(work, done=done)

        def selected_images():
            parts = []
            if image_checks:
                for cb in image_checks:
                    if cb.value and cb.data:
                        path = Path(str(cb.data))
                        parts.append({
                            "name": path.stem,
                            "image": str(path),
                            "group": group_name.value.strip() or "main",
                            "readonly": True,
                        })
                if parts:
                    return parts
            # fallback manual "nome=caminho"
            for line in (manual_images.value or "").splitlines():
                if "=" not in line:
                    continue
                name, path = line.split("=", 1)
                if name.strip() and path.strip():
                    parts.append({
                        "name": name.strip(),
                        "image": path.strip(),
                        "group": group_name.value.strip() or "main",
                        "readonly": True,
                    })
            if not parts:
                raise ValueError(t("super.select_images_first"))
            return parts

        def repack_now(_):
            if not out_img.value:
                state.toast(t("super.output_required"))
                return
            state.set_status(t("super.repacking"))
            set_progress(0.2)

            def work():
                size = int(device_size.value or inspection.get("size") or 0)
                if size <= 0:
                    raise ValueError(t("super.device_size_required"))
                groups = {group_name.value.strip() or "main": size}
                return state.super_manager.repack(out_img.value, device_size=size, groups=groups, partitions=selected_images())

            def done(res, err):
                set_progress(1.0 if res else 0.0)
                if err:
                    state.toast(str(err))
                    state.log_line(f"[ERRO] {err}", 40)
                    return
                state.log_line(f"[OK] super.img recompactada: {res.get('output', out_img.value)}")
                state.toast(t("super.repack_done"))
                state.set_status(t("super.repack_done"))
                state.safe_update()

            self.run_bg(work, done=done)

        manual_images = input_field(
            t("super.part_images"),
            multiline=True,
            min_lines=3,
            max_lines=6,
            value="system=\nvendor=\nproduct=\nsystem_ext=\nodm=",
        )

        return scroll_column([
            page_title(t("super.title")),
            card(ft.Column([
                section_title(t("super.inspect")),
                ft.Row([super_img, ft.IconButton(ft.Icons.FOLDER_OPEN, on_click=self.browse_file(super_img), tooltip=t("common.browse"))], wrap=True, spacing=8),
                ft.Row([
                    primary_button(t("super.inspect"), inspect, icon=ft.Icons.SEARCH),
                    primary_button(t("super.extract_images"), extract_images, icon=ft.Icons.UNARCHIVE),
                ], wrap=True, spacing=10),
                info,
                groups_text,
                ft.Container(content=ft.Column([table], scroll=ft.ScrollMode.AUTO), height=220),
                ft.Row([progress_label, progress_bar], spacing=10),
            ], spacing=10)),
            card(ft.Column([
                section_title(t("super.extracted_images")),
                ft.Row([out_dir, ft.IconButton(ft.Icons.FOLDER, on_click=self.browse_dir(out_dir), tooltip=t("common.browse"))], wrap=True, spacing=8),
                ft.Container(content=extracted_col, height=180),
                result,
            ], spacing=10)),
            card(ft.Column([
                section_title(t("super.repack")),
                ft.Row([device_size, group_name], wrap=True, spacing=10),
                out_img,
                manual_images,
                primary_button(t("super.repack_now"), repack_now, icon=ft.Icons.BUILD),
            ], spacing=10)),
        ])
