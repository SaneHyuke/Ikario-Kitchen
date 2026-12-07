"""Patching: zipalign, assinatura APK e patch de services.jar."""
from __future__ import annotations

import flet as ft

from ui.theme import MUTED, card, divider, input_field, outlined_button, page_title, primary_button, scroll_column, section_title
from ui.views.base_view import BaseView


class PatchingView(BaseView):
    view_key = "patching"

    def build(self) -> ft.Control:
        t = self.t
        state = self.state
        project = state.current_project

        apk_in = input_field(t("patching.input"), expand=True)
        apk_out = input_field(t("patching.output"), expand=True)
        services_jar = input_field(t("patching.services_jar"), expand=True)
        work_dir = input_field(
            t("patching.work_dir"),
            value=str(project.work_dir / "patch_work") if project else "",
            expand=True,
        )
        status = ft.Text("", size=12, color=MUTED, selectable=True)

        def on_input(path: str):
            apk_in.value = path
            name = path.rsplit("/", 1)[-1].rsplit("\\", 1)[-1]
            apk_out.value = path.rsplit(".", 1)[0] + "_signed." + name.rsplit(".", 1)[-1] if "." in name else path + "_signed"
            state.safe_update()

        def zipalign(_):
            if not apk_in.value or not apk_out.value:
                state.toast(t("patching.required"))
                return
            state.set_status(t("patching.zipaligning"))

            def work():
                return state.patching.zipalign(apk_in.value, apk_out.value)

            self.run_bg(work, done=lambda res, err: self._done(err, t("patching.zipalign_done")))

        def sign(_):
            if not apk_in.value or not apk_out.value:
                state.toast(t("patching.required"))
                return
            state.set_status(t("patching.signing"))

            def work():
                return state.patching.sign_apk(apk_in.value, apk_out.value)

            self.run_bg(work, done=lambda res, err: self._done(err, t("patching.sign_done")))

        def batch(_):
            if not work_dir.value:
                state.toast(t("patching.work_required"))
                return
            state.set_status(t("patching.batch_running"))

            def work():
                return state.patching.batch_zipalign_dir(work_dir.value)

            def done(res, err):
                if err:
                    self._done(err, "")
                else:
                    ok = sum(1 for item in res.get("results", []) if item.get("ok"))
                    self._done(None, f"{t('patching.batch_done')}: {ok}/{res.get('count', 0)}")

            self.run_bg(work, done=done)

        def patch_services(_):
            if not services_jar.value or not work_dir.value:
                state.toast(t("patching.services_required"))
                return
            state.set_status(t("patching.patch_running"))

            def work():
                return state.patching.patch_services_jar(services_jar.value, work_dir.value)

            def done(res, err):
                if err:
                    self._done(err, "")
                else:
                    count = res.get("patch", {}).get("count", 0)
                    self._done(None, f"{t('patching.patch_done')}: {count}")

            self.run_bg(work, done=done)

        return scroll_column(
            [
                page_title(t("patching.title")),
                card(
                    ft.Column(
                        [
                            section_title(t("patching.apk_tools")),
                            ft.Row(
                                [apk_in, ft.IconButton(ft.Icons.FOLDER_OPEN, on_click=self.browse_file(apk_in, callback=on_input), tooltip=t("common.browse"))],
                                wrap=True,
                                spacing=8,
                            ),
                            apk_out,
                            ft.Row(
                                [
                                    primary_button(t("patching.zipalign"), zipalign, icon=ft.Icons.ALIGN_HORIZONTAL_LEFT),
                                    primary_button(t("patching.sign"), sign, icon=ft.Icons.LOCK),
                                    outlined_button(t("patching.batch"), batch, icon=ft.Icons.FOLDER),
                                ],
                                wrap=True,
                                spacing=10,
                            ),
                            ft.Text(t("patching.apk_hint"), size=11, color=MUTED),
                        ],
                        spacing=10,
                    )
                ),
                card(
                    ft.Column(
                        [
                            section_title(t("patching.framework")),
                            ft.Row(
                                [services_jar, ft.IconButton(ft.Icons.FOLDER_OPEN, on_click=self.browse_file(services_jar), tooltip=t("common.browse"))],
                                wrap=True,
                                spacing=8,
                            ),
                            ft.Row(
                                [work_dir, ft.IconButton(ft.Icons.FOLDER, on_click=self.browse_dir(work_dir), tooltip=t("common.browse"))],
                                wrap=True,
                                spacing=8,
                            ),
                            primary_button(t("patching.patch_services"), patch_services, icon=ft.Icons.SECURITY),
                            ft.Text(t("patching.framework_hint"), size=11, color=MUTED),
                            divider(),
                            status,
                        ],
                        spacing=10,
                    )
                ),
            ]
        )

    def _done(self, error, message: str) -> None:
        if error:
            self.state.toast(str(error))
            self.state.log_line(str(error), 40)
            return
        self.state.set_status(message)
        self.state.toast(message)
