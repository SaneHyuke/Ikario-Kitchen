"""Extrator inteligente de ROMs (ZIP/TAR/Payload/Super/Imagens)."""
from __future__ import annotations

from pathlib import Path

import flet as ft

from ui.theme import ACCENT, MUTED, SUCCESS, card, divider, input_field, outlined_button, page_title, primary_button, scroll_column, section_title
from ui.views.base_view import BaseView


class ExtractorView(BaseView):
    view_key = "extractor"

    def build(self) -> ft.Control:
        t = self.t
        state = self.state
        project = state.current_project

        src = input_field(t("extractor.source"), expand=True)
        out = input_field(t("extractor.output"), value=str(project.work_dir) if project else "", expand=True)
        detected = ft.Text("-", color=MUTED, size=13)
        result = ft.Text("", color=MUTED, size=12, selectable=True)

        def on_source(path: str):
            src.value = path
            try:
                detected.value = state.extractor.detect_type(Path(path))
            except Exception as exc:
                detected.value = str(exc)
            state.safe_update()

        def detect(_=None):
            if not src.value:
                state.toast(t("extractor.source_required"))
                return
            try:
                detected.value = state.extractor.detect_type(Path(src.value))
                state.safe_update()
            except Exception as exc:
                state.toast(str(exc))

        def extract(_):
            if not src.value:
                state.toast(t("extractor.source_required"))
                return
            if not out.value:
                state.toast(t("extractor.output_required"))
                return
            state.set_status(t("extractor.working"))
            state.set_progress(0.1)

            def work():
                return state.extractor.extract(src.value, out.value)

            def done(res, err):
                state.set_progress(1.0 if res else 0.0)
                if err:
                    state.toast(str(err))
                    state.set_status(t("extractor.failed"))
                    return
                result.value = f"{t('extractor.extraction_done')}: {res.get('output', out.value)}"
                state.set_status(t("extractor.extraction_done"))
                state.toast(t("extractor.extraction_done"))
                state.safe_update()

            self.run_bg(work, done=done)

        def import_input(_):
            if not src.value:
                state.toast(t("extractor.source_required"))
                return
            if not project:
                state.toast(t("dashboard.no_projects"))
                return

            def work():
                return state.project_manager.import_input(project.name, src.value)

            def done(res, err):
                if err:
                    state.toast(str(err))
                else:
                    state.toast(t("dashboard.imported") + f": {Path(str(res)).name}")

            self.run_bg(work, done=done)

        return scroll_column(
            [
                page_title(t("extractor.title")),
                card(
                    ft.Column(
                        [
                            section_title(t("extractor.selection")),
                            ft.Row(
                                [src, ft.IconButton(ft.Icons.FOLDER_OPEN, on_click=self.browse_file(src), tooltip=t("common.browse"))],
                                spacing=8,
                                wrap=True,
                            ),
                            ft.Row(
                                [out, ft.IconButton(ft.Icons.FOLDER, on_click=self.browse_dir(out), tooltip=t("common.browse"))],
                                spacing=8,
                                wrap=True,
                            ),
                            ft.Row(
                                [
                                    ft.Text(f"{t('extractor.detected')}: ", color=MUTED),
                                    detected,
                                    outlined_button(t("extractor.detect"), detect, icon=ft.Icons.SEARCH),
                                ],
                                wrap=True,
                                spacing=10,
                            ),
                            ft.Row(
                                [
                                    primary_button(t("extractor.extract"), extract, icon=ft.Icons.PLAY_ARROW),
                                    outlined_button(t("extractor.import_input"), import_input, icon=ft.Icons.FILE_UPLOAD),
                                ],
                                wrap=True,
                                spacing=10,
                            ),
                            result,
                        ],
                        spacing=12,
                    )
                ),
                card(
                    ft.Column(
                        [
                            section_title(t("extractor.supported")),
                            divider(),
                            ft.Text(t("extractor.supported_hint"), size=12, color=MUTED, selectable=True),
                        ],
                        spacing=8,
                    )
                ),
            ]
        )
