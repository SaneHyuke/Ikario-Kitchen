"""Views de partições e do super.img dinâmico."""
from __future__ import annotations

from pathlib import Path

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
    """Inspeção e repack de super.img com lpdump/lpmake."""

    view_key = "super"

    def build(self) -> ft.Control:
        t = self.t
        state = self.state
        project = state.current_project

        super_img = input_field(t("super.image"), expand=True)
        info = ft.Text(t("super.hint"), color=MUTED, size=12, selectable=True)
        groups_text = ft.Text("", color=MUTED, size=12, selectable=True)
        command_preview = ft.Text("", color=MUTED, size=11, selectable=True)
        table = ft.DataTable(
            columns=[
                ft.DataColumn(ft.Text(t("super.partition"))),
                ft.DataColumn(ft.Text(t("super.group_col"))),
                ft.DataColumn(ft.Text(t("super.size"))),
                ft.DataColumn(ft.Text(t("super.readonly"))),
            ],
            rows=[],
        )
        out_img = input_field(
            t("super.output"),
            value=str(project.output_dir / "super.new.img") if project else "",
            expand=True,
        )
        device_size = input_field(t("super.device_size"), width=260)
        group_name = input_field(t("super.group"), value="main", width=200)
        part_images = input_field(
            t("super.part_images"),
            multiline=True,
            min_lines=4,
            max_lines=8,
            value="system=\nvendor=\nproduct=\nsystem_ext=\nodm=",
        )

        def inspect(_):
            if not super_img.value:
                state.toast(t("super.required"))
                return
            state.set_status(t("super.inspecting"))

            def work():
                return state.super_manager.inspect(super_img.value)

            def done(res, err):
                if err:
                    state.toast(str(err))
                    return
                table.rows.clear()
                for part in res.get("partitions", []):
                    size = part.get("size") or 0
                    table.rows.append(
                        ft.DataRow(
                            cells=[
                                ft.DataCell(ft.Text(str(part.get("name", "")))),
                                ft.DataCell(ft.Text(str(part.get("group", "")))),
                                ft.DataCell(ft.Text(f"{size} ({size / 1024 / 1024:.2f} MB)" if size else "-")),
                                ft.DataCell(ft.Text(str(part.get("readonly", "")))),
                            ]
                        )
                    )
                groups = res.get("groups", [])
                groups_text.value = "\n".join(
                    f"{g.get('name')}: max={g.get('maximum_size')} flags={g.get('flags')}" for g in groups
                ) or t("super.no_groups")
                size = res.get("size") or 0
                used = res.get("used") or 0
                free = res.get("free_estimate")
                line = f"{t('super.image')}: {res.get('image', '')} | {t('super.size')}: {size}"
                if free is not None:
                    line += f" | {t('super.used')}: {used} | {t('super.free')}: {free}"
                if res.get("error"):
                    line += f" | {t('common.warning')}: {res['error']}"
                info.value = line
                if size:
                    device_size.value = str(size)
                state.set_status(t("super.inspect_done"))
                state.safe_update()

            self.run_bg(work, done=done)

        def partitions_from_field():
            parts = []
            group = group_name.value.strip() or "main"
            for line in (part_images.value or "").splitlines():
                if "=" not in line:
                    continue
                name, path = line.split("=", 1)
                if name.strip() and path.strip():
                    parts.append({"name": name.strip(), "image": path.strip(), "group": group, "readonly": True})
            if not parts:
                raise ValueError(t("super.part_images_hint"))
            return parts

        def preview(_):
            try:
                size = int((device_size.value or "0").strip() or 0)
                groups = {group_name.value.strip() or "main": size}
                cmd = state.super_manager.build_lpmake_command(
                    output=out_img.value or "super.new.img",
                    device_size=size,
                    groups=groups,
                    partitions=partitions_from_field(),
                )
                command_preview.value = " ".join(str(c) for c in cmd)
            except Exception as exc:
                state.toast(str(exc))
            state.safe_update()

        def repack(_):
            if not out_img.value or not device_size.value:
                state.toast(t("super.required_repack"))
                return
            state.set_status(t("super.repacking"))

            def work():
                size = int(device_size.value.strip())
                groups = {group_name.value.strip() or "main": size}
                return state.super_manager.repack(out_img.value, device_size=size, groups=groups, partitions=partitions_from_field())

            def done(res, err):
                if err:
                    state.toast(str(err))
                    return
                state.set_status(t("super.repack_done"))
                state.toast(f"{t('super.repack_done')}: {res.get('output', out_img.value)}")

            self.run_bg(work, done=done)

        return scroll_column(
            [
                page_title(t("super.title")),
                card(
                    ft.Column(
                        [
                            section_title(t("super.inspect")),
                            ft.Row(
                                [super_img, ft.IconButton(ft.Icons.FOLDER_OPEN, on_click=self.browse_file(super_img), tooltip=t("common.browse"))],
                                wrap=True,
                                spacing=8,
                            ),
                            primary_button(t("super.inspect"), inspect, icon=ft.Icons.SEARCH),
                            info,
                            groups_text,
                            ft.Container(content=ft.Column([table], scroll=ft.ScrollMode.AUTO), height=260),
                        ],
                        spacing=10,
                    )
                ),
                card(
                    ft.Column(
                        [
                            section_title(t("super.repack")),
                            ft.Row([device_size, group_name], wrap=True, spacing=10),
                            part_images,
                            out_img,
                            ft.Row(
                                [
                                    primary_button(t("super.repack"), repack, icon=ft.Icons.BUILD),
                                    outlined_button(t("super.preview"), preview, icon=ft.Icons.CODE),
                                ],
                                wrap=True,
                                spacing=10,
                            ),
                            command_preview,
                        ],
                        spacing=10,
                    )
                ),
            ]
        )
