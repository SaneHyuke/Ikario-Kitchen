"""Boot: unpack/repack com magiskboot e patch de fstab."""
from __future__ import annotations

import flet as ft

from ui.theme import MUTED, card, divider, input_field, outlined_button, page_title, primary_button, scroll_column, section_title
from ui.views.base_view import BaseView


class BootView(BaseView):
    view_key = "boot"

    def build(self) -> ft.Control:
        t = self.t
        state = self.state
        project = state.current_project

        boot_img = input_field(t("boot.image"), expand=True)
        unpack_dir = input_field(
            t("boot.unpack_dir"),
            value=str(project.work_dir / "boot_unpacked") if project else "",
            expand=True,
        )
        out_img = input_field(
            t("boot.output_image"),
            value=str(project.output_dir / "new-boot.img") if project else "",
            expand=True,
        )
        status = ft.Text("", size=12, color=MUTED, selectable=True)

        def unpack(_):
            if not boot_img.value or not unpack_dir.value:
                state.toast(t("boot.required"))
                return
            state.set_status(t("boot.unpacking"))

            def work():
                return state.boot.unpack(boot_img.value, unpack_dir.value)

            def done(res, err):
                if err:
                    state.toast(str(err))
                    status.value = str(err)
                else:
                    status.value = f"{t('boot.unpack_done')}: {res.get('output', unpack_dir.value)}"
                    state.set_status(t("boot.unpack_done"))
                    state.toast(t("boot.unpack_done"))
                state.safe_update()

            self.run_bg(work, done=done)

        def repack(_):
            if not unpack_dir.value or not out_img.value:
                state.toast(t("boot.required_repack"))
                return
            state.set_status(t("boot.repacking"))

            def work():
                return state.boot.repack(unpack_dir.value, out_img.value)

            def done(res, err):
                if err:
                    state.toast(str(err))
                    status.value = str(err)
                else:
                    status.value = f"{t('boot.repack_done')}: {res.get('output', out_img.value)}"
                    state.set_status(t("boot.repack_done"))
                    state.toast(t("boot.repack_done"))
                state.safe_update()

            self.run_bg(work, done=done)

        def patch(_):
            if not unpack_dir.value:
                state.toast(t("boot.required_patch"))
                return
            state.set_status(t("boot.patching"))

            def work():
                fstabs = state.boot.find_fstab_files(unpack_dir.value)
                if not fstabs:
                    raise RuntimeError(t("boot.fstab_none"))
                return [state.boot.patch_fstab_remove_verity(path) for path in fstabs]

            def done(res, err):
                if err:
                    state.toast(str(err))
                    status.value = str(err)
                else:
                    status.value = f"{t('boot.patch_done')}: {len(res)}"
                    state.set_status(t("boot.patch_done"))
                    state.toast(t("boot.patch_done"))
                state.safe_update()

            self.run_bg(work, done=done)

        return scroll_column(
            [
                page_title(t("boot.title")),
                card(
                    ft.Column(
                        [
                            section_title(t("boot.operations")),
                            ft.Row(
                                [boot_img, ft.IconButton(ft.Icons.FOLDER_OPEN, on_click=self.browse_file(boot_img), tooltip=t("common.browse"))],
                                wrap=True,
                                spacing=8,
                            ),
                            ft.Row(
                                [unpack_dir, ft.IconButton(ft.Icons.FOLDER, on_click=self.browse_dir(unpack_dir), tooltip=t("common.browse"))],
                                wrap=True,
                                spacing=8,
                            ),
                            out_img,
                            ft.Row(
                                [
                                    primary_button(t("boot.unpack"), unpack, icon=ft.Icons.UNARCHIVE),
                                    primary_button(t("boot.repack"), repack, icon=ft.Icons.BUILD),
                                    outlined_button(t("boot.patch_verity"), patch, icon=ft.Icons.SECURITY),
                                ],
                                wrap=True,
                                spacing=10,
                            ),
                            status,
                        ],
                        spacing=10,
                    )
                ),
                card(
                    ft.Column([section_title(t("boot.about")), divider(), ft.Text(t("boot.hint"), size=12, color=MUTED)], spacing=8)
                ),
            ]
        )
