"""Build: ZIP flashável, TAR Odin, imagem de partição e super.img."""
from __future__ import annotations

import flet as ft

from ui.theme import ACCENT, MUTED, card, chip, divider, input_field, outlined_button, page_title, primary_button, scroll_column, section_title
from ui.views.base_view import BaseView


class BuildView(BaseView):
    view_key = "build"

    def build(self) -> ft.Control:
        t = self.t
        state = self.state
        project = state.current_project
        out_dir = str(project.output_dir) if project else ""

        images_field = input_field(
            t("build.images"),
            multiline=True,
            min_lines=4,
            max_lines=8,
            value=str(project.work_dir) if project else "",
        )
        out_zip = input_field(t("build.output_zip"), value=f"{out_dir}/IkarioROM-flashable.zip" if project else "", expand=True)
        out_tar = input_field(t("build.output_tar"), value=f"{out_dir}/IkarioROM.tar" if project else "", expand=True)
        slot = ft.Dropdown(
            label=t("build.slot"),
            width=180,
            value=getattr(state, "slot", "auto") or "auto",
            options=[ft.dropdown.Option(x) for x in ("auto", "a", "b", "a_only")],
            on_select=lambda e: setattr(state, "slot", e.control.value or "auto"),
        )
        status = ft.Text("", size=12, color=MUTED, selectable=True)

        source_dir = input_field(
            t("build.partition_source"),
            value=str(project.work_dir / "system") if project else "",
            expand=True,
        )
        part_image = input_field(t("build.partition_image"), value=f"{out_dir}/system.new.img" if project else "", expand=True)
        part_fs = ft.Dropdown(
            label=t("build.fs"),
            width=180,
            value="erofs",
            options=[ft.dropdown.Option(x) for x in ("erofs", "ext4", "f2fs")],
        )
        label = input_field(t("build.label"), value="system", width=200)

        super_images = input_field(t("build.super_images"), multiline=True, min_lines=4, max_lines=6)
        super_out = input_field(t("build.super_output"), value=f"{out_dir}/super.new.img" if project else "", expand=True)

        def collect_lines() -> list[str]:
            return [line.strip() for line in (images_field.value or "").splitlines() if line.strip()]

        def build_zip(_):
            imgs = collect_lines()
            if not imgs:
                state.toast(t("build.images_required"))
                return
            state.set_status(t("build.building_zip"))
            state.set_progress(0.1)

            def work():
                return state.builder.build_flashable_zip(out_zip.value, imgs)

            def done(res, err):
                state.set_progress(1.0 if res else 0.0)
                if err:
                    self._done(err, "")
                else:
                    status.value = f"{t('build.zip_done')}: {res.get('output', out_zip.value)}"
                    self._done(None, t("build.zip_done"))
                state.safe_update()

            self.run_bg(work, done=done)

        def build_tar(_):
            files = collect_lines()
            if not files:
                state.toast(t("build.images_required"))
                return
            state.set_status(t("build.building_tar"))

            def work():
                return state.builder.build_tar(out_tar.value, files)

            self.run_bg(work, done=lambda res, err: self._done(err, t("build.tar_done")))

        def build_partition(_):
            if not source_dir.value or not part_image.value:
                state.toast(t("build.partition_required"))
                return
            state.set_status(t("build.building_partition"))

            def work():
                return state.builder.build_partition_image(
                    source_dir.value,
                    part_image.value,
                    fs=part_fs.value or "erofs",
                    label=label.value.strip(),
                )

            self.run_bg(work, done=lambda res, err: self._done(err, t("build.partition_done")))

        def build_super(_):
            mapping: dict[str, str] = {}
            for line in (super_images.value or "").splitlines():
                if "=" in line:
                    name, path = line.split("=", 1)
                    if name.strip() and path.strip():
                        mapping[name.strip()] = path.strip()
            if not mapping:
                state.toast(t("build.super_required"))
                return
            state.set_status(t("build.building_super"))

            def work():
                return state.builder.build_super(mapping, super_out.value)

            self.run_bg(work, done=lambda res, err: self._done(err, t("build.super_done")))

        package_card = card(
            ft.Column(
                [
                    section_title(t("build.flashable")),
                    ft.Row(
                        [slot, ft.Text(f"{t('build.slot_hint')}", size=11, color=MUTED)],
                        wrap=True,
                        spacing=10,
                    ),
                    images_field,
                    out_zip,
                    primary_button(t("build.build_zip"), build_zip, icon=ft.Icons.ARCHIVE),
                    divider(),
                    out_tar,
                    outlined_button(t("build.build_tar"), build_tar, icon=ft.Icons.ARCHIVE),
                    ft.Text(t("build.zip_hint"), size=11, color=MUTED),
                ],
                spacing=10,
            )
        )
        image_card = card(
            ft.Column(
                [
                    section_title(t("build.partition_section")),
                    ft.Row(
                        [source_dir, ft.IconButton(ft.Icons.FOLDER, on_click=self.browse_dir(source_dir), tooltip=t("common.browse"))],
                        wrap=True,
                        spacing=8,
                    ),
                    ft.Row([part_fs, label], wrap=True, spacing=10),
                    part_image,
                    primary_button(t("build.build_partition"), build_partition, icon=ft.Icons.BUILD),
                ],
                spacing=10,
            )
        )
        super_card = card(
            ft.Column(
                [
                    section_title(t("build.super_section")),
                    super_images,
                    super_out,
                    primary_button(t("build.build_super"), build_super, icon=ft.Icons.LAYERS),
                ],
                spacing=10,
            )
        )
        boot_card = card(
            ft.Column(
                [
                    section_title(t("build.boot_section")),
                    ft.Text(t("build.boot_hint"), size=12, color=MUTED),
                    primary_button(t("build.open_bootlab"), lambda _: state.navigate("boot"), icon=ft.Icons.MEMORY),
                ],
                spacing=10,
            )
        )

        cards = {
            "package": package_card,
            "image": image_card,
            "super": super_card,
            "boot": boot_card,
        }
        mode = {"value": "package"}
        chips_row = ft.Row(wrap=True, spacing=8)

        def select_mode(key: str) -> None:
            mode["value"] = key
            for card_key, control in cards.items():
                control.visible = card_key == key
            chips_row.controls.clear()
            for card_key, label_key, icon in (
                ("package", "build.mode_package", ft.Icons.INVENTORY_2_OUTLINED),
                ("image", "build.mode_image", ft.Icons.STORAGE_OUTLINED),
                ("super", "build.mode_super", ft.Icons.LAYERS_OUTLINED),
                ("boot", "build.mode_boot", ft.Icons.MEMORY_OUTLINED),
            ):
                chips_row.controls.append(
                    chip(
                        t(label_key),
                        icon=icon,
                        selected=card_key == key,
                        color=ACCENT,
                        on_click=lambda _e, k=card_key: select_mode(k),
                    )
                )
            state.safe_update()

        select_mode("package")

        return scroll_column(
            [
                page_title(t("build.title")),
                ft.Row([chips_row], wrap=True),
                package_card,
                image_card,
                super_card,
                boot_card,
                ft.Container(content=status, padding=ft.Padding.symmetric(horizontal=4)),
            ]
        )

    def _done(self, error, message: str) -> None:
        if error:
            self.state.toast(str(error))
            self.state.log_line(str(error), 40)
            return
        self.state.set_status(message)
        self.state.toast(message)
