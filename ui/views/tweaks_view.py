"""Tweaks: debloater, editor de build.prop e presets Samsung CSC/OMC."""
from __future__ import annotations

from pathlib import Path

import flet as ft

from core.props import read_build_prop, write_build_prop
from ui.theme import (
    ACCENT,
    BORDER,
    MUTED,
    SUCCESS,
    SURFACE_CONTAINER_LOW,
    card,
    data_grid,
    divider,
    input_field,
    outlined_button,
    page_title,
    primary_button,
    scroll_column,
    section_title,
)
from ui.views.base_view import BaseView


class TweaksView(BaseView):
    view_key = "tweaks"

    def build(self) -> ft.Control:
        t = self.t
        state = self.state
        project = state.current_project

        # ---------------- debloater ----------------
        system_root = input_field(
            t("tweaks.system_root"),
            value=str(project.work_dir / "system") if project else "",
            expand=True,
        )
        categories = state.debloater.categories()
        category = ft.Dropdown(
            label=t("tweaks.category"),
            width=260,
            value=categories[0] if categories else None,
            options=[ft.dropdown.Option(c) for c in categories],
        )
        packages = ft.Column(spacing=2, scroll=ft.ScrollMode.AUTO, height=230)
        checks: list[ft.Checkbox] = []

        def load_entries(_=None):
            packages.controls.clear()
            checks.clear()
            try:
                for pkg in state.debloater.entries(category.value or ""):
                    cb = ft.Checkbox(label=pkg, value=False)
                    checks.append(cb)
                    packages.controls.append(cb)
            except Exception as exc:
                state.toast(str(exc))
            state.safe_update()

        def remove_selected(_):
            if not system_root.value:
                state.toast(t("tweaks.system_required"))
                return
            selected = [cb.label for cb in checks if cb.value]
            if not selected:
                state.toast(t("tweaks.select_packages"))
                return
            backup = Path(system_root.value).parent / "debloat_backup"
            state.set_status(t("tweaks.removing"))
            self.run_bg(
                lambda: state.debloater.remove_packages(system_root.value, selected, backup_dir=backup),
                done=lambda res, err: (
                    state.toast(str(err))
                    if err
                    else state.toast(f"{t('tweaks.removed')}: {len(res['removed'])} | {t('tweaks.not_found')}: {len(res['not_found'])}")
                ),
            )

        category.on_select = load_entries
        load_entries()

        # ---------------- build.prop ----------------
        prop_path = input_field(
            t("tweaks.prop_path"),
            value=str(project.work_dir / "system" / "system" / "build.prop") if project else "",
            expand=True,
        )
        prop_key = input_field(t("tweaks.prop_key"), expand=True)
        prop_value = input_field(t("tweaks.prop_value"), expand=True)
        prop_status = ft.Text("", color=MUTED, size=11, selectable=True)
        prop_table = data_grid(
            columns=[ft.DataColumn(ft.Text(t("tweaks.key"))), ft.DataColumn(ft.Text(t("tweaks.value")))],
            rows=[],
        )
        prop_data: dict[str, dict] = {"all": {}}

        def load_prop(_=None):
            if not prop_path.value:
                state.toast(t("tweaks.prop_required"))
                return

            def work():
                return read_build_prop(prop_path.value)

            def done(props, err):
                if err:
                    state.toast(str(err))
                    return
                prop_data["all"] = props
                prop_table.rows.clear()
                common = [
                    "ro.product.model", "ro.product.brand", "ro.product.device", "ro.product.name",
                    "ro.build.version.release", "ro.build.version.sdk", "ro.build.display.id", "ro.build.fingerprint",
                ]
                keys = [k for k in common if k in props] + [k for k in props if k not in common]
                for key in keys[:120]:
                    def make_select(k=key):
                        def _sel(_e):
                            prop_key.value = k
                            prop_value.value = prop_data["all"].get(k, "")
                            state.safe_update()
                        return _sel
                    prop_table.rows.append(
                        ft.DataRow(
                            cells=[
                                ft.DataCell(ft.TextButton(key, on_click=make_select())),
                                ft.DataCell(ft.Text(props.get(key, ""), size=11, selectable=True)),
                            ]
                        )
                    )
                prop_status.value = f"{t('tweaks.prop_loaded')}: {len(props)}"
                if keys:
                    prop_key.value = keys[0]
                    prop_value.value = props.get(keys[0], "")
                state.safe_update()

            self.run_bg(work, done=done)

        def save_prop(_):
            if not prop_path.value or not prop_key.value:
                state.toast(t("tweaks.prop_required_fields"))
                return
            key = prop_key.value.strip()
            value = prop_value.value or ""

            def work():
                return write_build_prop(prop_path.value, {key: value})

            def done(res, err):
                if err:
                    state.toast(str(err))
                else:
                    prop_data["all"][key] = value
                    prop_status.value = f"{t('tweaks.prop_saved')}: {key}"
                    state.toast(t("tweaks.prop_saved"))
                    load_prop()
                state.safe_update()

            self.run_bg(work, done=done)

        # ---------------- Samsung CSC ----------------
        csc_path = input_field(t("tweaks.csc_file"), expand=True)
        csc_status = ft.Text("", color=MUTED, size=11, selectable=True)
        features_view = ft.Column(spacing=2, scroll=ft.ScrollMode.AUTO, height=200)
        preset_checks: list[tuple[str, ft.Checkbox]] = []
        presets = state.samsung_csc.list_presets()
        preset_column = ft.Column(spacing=2)
        for name, updates in presets.items():
            cb = ft.Checkbox(label=f"{name} ({', '.join(updates.keys())})", value=False)
            preset_checks.append((name, cb))
            preset_column.controls.append(cb)

        def load_csc(_=None):
            if not csc_path.value:
                state.toast(t("tweaks.csc_required"))
                return
            state.set_status(t("tweaks.csc_loading"))

            def work():
                return state.samsung_csc.load_cscfeature(csc_path.value)

            def done(res, err):
                if err:
                    state.toast(str(err))
                    return
                csc_status.value = f"{t('tweaks.csc_method')}: {res.get('method')} | {t('tweaks.csc_features')}: {len(res.get('features', {}))}"
                features_view.controls.clear()
                for key, value in list(res.get("features", {}).items())[:200]:
                    features_view.controls.append(ft.Text(f"{key} = {value}", size=11, selectable=True))
                state.set_status(t("tweaks.csc_loaded"))
                state.safe_update()

            self.run_bg(work, done=done)

        def apply_csc(_):
            if not csc_path.value:
                state.toast(t("tweaks.csc_required"))
                return
            selected = [name for name, cb in preset_checks if cb.value]
            if not selected:
                state.toast(t("tweaks.csc_select_preset"))
                return
            state.set_status(t("tweaks.csc_applying"))

            def work():
                return state.samsung_csc.apply_presets(csc_path.value, selected, enabled=True)

            def done(res, err):
                if err:
                    state.toast(str(err))
                    return
                state.set_status(t("tweaks.csc_applied"))
                state.toast(f"{t('tweaks.csc_applied')}: {', '.join(res['presets'])}")
                load_csc()

            self.run_bg(work, done=done)

        return scroll_column(
            [
                page_title(t("tweaks.title")),
                card(
                    ft.Column(
                        [
                            section_title(t("tweaks.debloater")),
                            ft.Row(
                                [system_root, ft.IconButton(ft.Icons.FOLDER, on_click=self.browse_dir(system_root), tooltip=t("common.browse"))],
                                wrap=True,
                                spacing=8,
                            ),
                            ft.Row(
                                [category, outlined_button(t("tweaks.scan"), load_entries, icon=ft.Icons.SEARCH)],
                                wrap=True,
                                spacing=10,
                            ),
                            ft.Container(
                                bgcolor=SURFACE_CONTAINER_LOW,
                                border=ft.Border.all(1, BORDER),
                                border_radius=20,
                                padding=12,
                                content=packages,
                            ),
                            primary_button(t("tweaks.remove"), remove_selected, icon=ft.Icons.DELETE_OUTLINE),
                        ],
                        spacing=10,
                    )
                ),
                card(
                    ft.Column(
                        [
                            section_title(t("tweaks.prop_editor")),
                            ft.Row(
                                [prop_path, ft.IconButton(ft.Icons.FOLDER_OPEN, on_click=self.browse_file(prop_path), tooltip=t("common.browse"))],
                                wrap=True,
                                spacing=8,
                            ),
                            ft.Container(content=ft.Column([prop_table], scroll=ft.ScrollMode.AUTO), height=220),
                            prop_key,
                            prop_value,
                            ft.Row(
                                [
                                    outlined_button(t("tweaks.prop_load"), load_prop, icon=ft.Icons.SEARCH),
                                    primary_button(t("common.save"), save_prop, icon=ft.Icons.SAVE),
                                ],
                                wrap=True,
                                spacing=10,
                            ),
                            prop_status,
                        ],
                        spacing=10,
                    )
                ),
                card(
                    ft.Column(
                        [
                            section_title(t("tweaks.csc")),
                            ft.Row(
                                [csc_path, ft.IconButton(ft.Icons.FOLDER_OPEN, on_click=self.browse_file(csc_path), tooltip=t("common.browse"))],
                                wrap=True,
                                spacing=8,
                            ),
                            ft.Row(
                                [
                                    primary_button(t("tweaks.csc_load"), load_csc, icon=ft.Icons.SEARCH),
                                    outlined_button(t("tweaks.csc_apply"), apply_csc, icon=ft.Icons.CHECK),
                                ],
                                wrap=True,
                                spacing=10,
                            ),
                            csc_status,
                            divider(),
                            section_title(t("tweaks.csc_presets")),
                            preset_column,
                            divider(),
                            section_title(t("tweaks.csc_features")),
                            ft.Container(
                                bgcolor=SURFACE_CONTAINER_LOW,
                                border=ft.Border.all(1, BORDER),
                                border_radius=20,
                                padding=12,
                                content=features_view,
                            ),
                        ],
                        spacing=10,
                    )
                ),
            ]
        )
