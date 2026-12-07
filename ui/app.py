from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable, Optional

import flet as ft

from core.binary_manager import BinaryManager
from core.boot import BootManager
from core.builder import Builder
from core.config import APP_NAME, VERSION, ensure_app_dirs, get_platform_key
from core.debloater import Debloater
from core.extractor import Extractor
from core.i18n import I18n
from core.logger import get_logger, setup_logger
from core.partition import PartitionManager
from core.project_manager import ProjectManager
from core.props import read_build_prop, write_build_prop
from ui.components.log_panel import LogPanel


BG = "#121212"
CARD = "#1E1E1E"
CARD_ALT = "#242424"
ACCENT = "#00A8E8"
TEXT = "#EAEAEA"
MUTED = "#A0A0A0"


def card(content, **kwargs):
    return ft.Container(bgcolor=CARD, border_radius=12, padding=16, content=content, **kwargs)


class IkarioApp:
    def __init__(self, page: ft.Page):
        self.page = page
        self.i18n = I18n("pt_BR")
        self.pm = ProjectManager()
        self.binaries = BinaryManager()
        self.extractor = Extractor(self.binaries)
        self.partitions = PartitionManager(self.binaries)
        self.boot = BootManager(self.binaries)
        self.builder = Builder(self.binaries)
        self.debloater = Debloater()
        self.current_project = None
        self.log_panel = LogPanel(title=self.t("logs.title"), on_export=self.export_log)
        self.logger = setup_logger(listener=self._on_log)
        self.log = get_logger()

        self.page.title = f"{APP_NAME} v{VERSION}"
        self.page.theme_mode = ft.ThemeMode.DARK
        self.page.bgcolor = BG
        self.page.padding = 0
        # Flet 1.x uses page.window.*, older versions used page.window_min_*
        try:
            self.page.window.min_width = 1100
            self.page.window.min_height = 720
        except Exception:
            try:
                self.page.window_min_width = 1100
                self.page.window_min_height = 720
            except Exception:
                pass

        self.status_text = ft.Text("Pronto.", color=MUTED, size=12)
        self.project_dropdown = ft.Dropdown(label=self.t("dashboard.current"), width=320, options=[], on_select=self.on_project_change)
        self.content_area = ft.Container(expand=True, padding=20)
        self.nav_rail = None
        self.file_picker = ft.FilePicker()
        self.dir_picker = ft.FilePicker()
        self.save_picker = ft.FilePicker()
        # Flet 1.x: FilePicker is a Service (not a Control/overlay)
        try:
            self.page.services.extend([self.file_picker, self.dir_picker, self.save_picker])
        except Exception:
            self.page.overlay.extend([self.file_picker, self.dir_picker, self.save_picker])

        self._build_shell()
        self.refresh_projects()
        self.show_dashboard()

    def t(self, key: str, **kwargs) -> str:
        return self.i18n.t(key, **kwargs)

    def _on_log(self, line: str):
        self.log_panel.log(line)
        try:
            self.log_panel.list_view.update()
        except Exception:
            pass

    async def export_log(self):
        if not self.log_panel.list_view.controls:
            return
        def on_result(e: ft.FilePickerResultEvent):
            if not e.path:
                return
            Path(e.path).write_text("\n".join([c.value for c in self.log_panel.list_view.controls if isinstance(c, ft.Text)]), encoding="utf-8")
            self.toast(f"Log exportado: {e.path}")
        self.save_picker.on_result = on_result
        await self.save_picker.save_file(file_name="ikario-kitchen.log")

    def toast(self, msg: str):
        sb = ft.SnackBar(ft.Text(msg))
        try:
            # Flet 1.x
            self.page.open(sb)
        except Exception:
            self.page.snack_bar = sb
            self.page.snack_bar.open = True
            self.page.update()

    def set_status(self, msg: str):
        self.status_text.value = msg
        try:
            self.status_text.update()
        except Exception:
            pass

    def run_bg(self, fn: Callable, *args, done: Optional[Callable] = None):
        def worker():
            try:
                result = fn(*args)
                if done:
                    done(result, None)
            except Exception as e:
                self.log.exception("Erro: %s", e)
                if done:
                    done(None, e)
        threading.Thread(target=worker, daemon=True).start()

    def _build_shell(self):
        self.nav_rail = ft.NavigationRail(
            selected_index=0,
            label_type=ft.NavigationRailLabelType.ALL,
            min_width=90,
            min_extended_width=220,
            extended=False,
            bgcolor="#181818",
            indicator_color="#11394A",
            destinations=[
                ft.NavigationRailDestination(icon=ft.Icons.DASHBOARD_OUTLINED, selected_icon=ft.Icons.DASHBOARD, label=self.t("nav.dashboard")),
                ft.NavigationRailDestination(icon=ft.Icons.FOLDER_ZIP_OUTLINED, selected_icon=ft.Icons.FOLDER_ZIP, label=self.t("nav.extractor")),
                ft.NavigationRailDestination(icon=ft.Icons.STORAGE_OUTLINED, selected_icon=ft.Icons.STORAGE, label=self.t("nav.partitions")),
                ft.NavigationRailDestination(icon=ft.Icons.MEMORY_OUTLINED, selected_icon=ft.Icons.MEMORY, label=self.t("nav.boot")),
                ft.NavigationRailDestination(icon=ft.Icons.CLEANING_SERVICES_OUTLINED, selected_icon=ft.Icons.CLEANING_SERVICES, label=self.t("nav.debloater")),
                ft.NavigationRailDestination(icon=ft.Icons.BUILD_OUTLINED, selected_icon=ft.Icons.BUILD, label=self.t("nav.builder")),
                ft.NavigationRailDestination(icon=ft.Icons.SETTINGS_OUTLINED, selected_icon=ft.Icons.SETTINGS, label=self.t("nav.settings")),
            ],
            on_change=self.on_nav_change,
        )

        header = ft.Container(
            bgcolor="#1A1A1A",
            padding=ft.Padding.symmetric(horizontal=20, vertical=12),
            content=ft.Row(
                [
                    ft.Row([
                        ft.Icon(ft.Icons.KITCHEN, color=ACCENT, size=28),
                        ft.Text(APP_NAME, size=22, weight=ft.FontWeight.BOLD),
                        ft.Container(
                            content=ft.Text(f"v{VERSION}", size=11, color=ACCENT),
                            bgcolor="#0F2A35",
                            padding=ft.Padding.symmetric(horizontal=8, vertical=4),
                            border_radius=8,
                        ),
                    ], spacing=10),
                    ft.Row([self.project_dropdown, ft.Text(f"Plataforma: {get_platform_key()}", color=MUTED, size=12)], spacing=16),
                ],
                alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
            ),
        )

        body = ft.Row([self.nav_rail, ft.VerticalDivider(width=1, color="#2A2A2A"), self.content_area], expand=True, spacing=0)
        footer = ft.Container(padding=ft.Padding.symmetric(horizontal=16, vertical=6), bgcolor="#161616", content=ft.Row([self.status_text], alignment=ft.MainAxisAlignment.SPACE_BETWEEN))

        self.page.add(ft.Column([header, body, ft.Container(padding=10, content=self.log_panel.container), footer], expand=True, spacing=0))

    def on_nav_change(self, e):
        idx = e.control.selected_index
        pages = [self.show_dashboard, self.show_extractor, self.show_partitions, self.show_boot, self.show_debloater, self.show_builder, self.show_settings]
        pages[idx]()
        self.page.update()

    # ---------------- Projects ----------------
    def refresh_projects(self):
        names = [p.name for p in self.pm.list_projects()]
        self.project_dropdown.options = [ft.dropdown.Option(n) for n in names]
        if self.current_project and self.current_project.name in names:
            self.project_dropdown.value = self.current_project.name
        elif names:
            self.project_dropdown.value = names[0]
            try:
                self.current_project = self.pm.load_project(names[0])
            except Exception:
                self.current_project = None
        else:
            self.project_dropdown.value = None
            self.current_project = None
        try:
            self.project_dropdown.update()
        except Exception:
            pass

    def on_project_change(self, e):
        name = e.control.value
        if name:
            self.current_project = self.pm.load_project(name)
            self.set_status(f"Projeto ativo: {name}")
            self.toast(f"Projeto ativo: {name}")

    def show_dashboard(self):
        name_field = ft.TextField(label=self.t("dashboard.new_project"), width=360)

        def create_project(_):
            if not name_field.value:
                self.toast("Informe um nome de projeto.")
                return
            try:
                self.current_project = self.pm.create_project(name_field.value.strip())
                name_field.value = ""
                self.refresh_projects()
                self.toast(f"Projeto criado: {self.current_project.name}")
                self.show_dashboard()
            except Exception as ex:
                self.toast(str(ex))

        def delete_project(_):
            if not self.current_project:
                return
            name = self.current_project.name
            try:
                self.pm.delete_project(name)
                self.current_project = None
                self.refresh_projects()
                self.toast(f"Projeto removido: {name}")
                self.show_dashboard()
            except Exception as ex:
                self.toast(str(ex))

        def clean_project(_):
            if not self.current_project:
                return
            try:
                self.pm.clean_project(self.current_project.name, keep_input=True)
                self.toast("Projeto limpo (work/output).")
            except Exception as ex:
                self.toast(str(ex))

        projects = self.pm.list_projects()
        rows = []
        for p in projects:
            rows.append(
                ft.Container(
                    bgcolor=CARD_ALT,
                    border_radius=10,
                    padding=12,
                    content=ft.Row([
                        ft.Row([ft.Icon(ft.Icons.FOLDER, color=ACCENT), ft.Column([ft.Text(p.name, weight=ft.FontWeight.BOLD), ft.Text(p.path, size=11, color=MUTED)], spacing=2)], spacing=10),
                        ft.Text(p.updated_at[:19].replace("T", " "), size=11, color=MUTED),
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                )
            )

        self.content_area.content = ft.Column([
            ft.Text(self.t("dashboard.title"), size=28, weight=ft.FontWeight.BOLD),
            card(ft.Row([name_field, ft.Button(self.t("common.create"), icon=ft.Icons.ADD, on_click=create_project, bgcolor=ACCENT, color="white"),
                          ft.OutlinedButton(self.t("common.clean"), on_click=clean_project),
                          ft.OutlinedButton(self.t("common.delete"), on_click=delete_project),
                          ft.OutlinedButton(self.t("common.refresh"), on_click=lambda _: (self.refresh_projects(), self.show_dashboard(), self.page.update()))], spacing=10, wrap=True)),
            card(ft.Column([ft.Text("Lista de projetos", weight=ft.FontWeight.BOLD), ft.Column(rows if rows else [ft.Text(self.t("dashboard.no_projects"), color=MUTED)], spacing=8)], spacing=10)),
        ], spacing=16, scroll=ft.ScrollMode.AUTO, expand=True)

    # ---------------- Extractor ----------------
    def show_extractor(self):
        src = ft.TextField(label=self.t("extractor.source"), expand=True)
        out = ft.TextField(label=self.t("extractor.output"), expand=True, value=str(self.current_project.work_dir) if self.current_project else "")
        detected = ft.Text("-", color=MUTED)

        async def pick_file(_):
            def on_pick(e: ft.FilePickerResultEvent):
                if e.files:
                    src.value = e.files[0].path
                    d = self.extractor.detect_type(Path(src.value))
                    detected.value = d
                    self.page.update()
            self.file_picker.on_result = on_pick
            await self.file_picker.pick_files(allow_multiple=False)

        async def pick_out(_):
            def on_pick(e: ft.FilePickerResultEvent):
                if e.path:
                    out.value = e.path
                    self.page.update()
            self.dir_picker.on_result = on_pick
            await self.dir_picker.get_directory_path()

        def do_extract(_):
            if not src.value:
                self.toast("Selecione um arquivo de origem.")
                return
            if not out.value:
                self.toast("Selecione o diretório de saída.")
                return
            self.set_status("Extraindo...")
            def work():
                return self.extractor.extract(src.value, out.value)
            def done(result, err):
                if err:
                    self.set_status("Falha na extração.")
                    self.toast(f"Erro: {err}")
                else:
                    self.set_status("Extração concluída.")
                    self.toast("Extração concluída.")
            self.run_bg(work, done=done)

        self.content_area.content = ft.Column([
            ft.Text(self.t("extractor.title"), size=28, weight=ft.FontWeight.BOLD),
            card(ft.Column([
                ft.Row([src, ft.IconButton(ft.Icons.FOLDER_OPEN, on_click=pick_file, tooltip=self.t("common.browse"))]),
                ft.Row([out, ft.IconButton(ft.Icons.FOLDER, on_click=pick_out, tooltip=self.t("common.browse"))]),
                ft.Row([ft.Text(self.t("extractor.detected") + ": "), detected]),
                ft.Button(self.t("extractor.extract"), icon=ft.Icons.PLAY_ARROW, bgcolor=ACCENT, color="white", on_click=do_extract),
            ], spacing=10)),
            card(ft.Text("Suporta: .zip, .tar, .tar.md5, .ozip, payload.bin e super.img (dinâmico). Imagens EXT4/EROFS/F2FS são detectadas no módulo de partições.", color=MUTED)),
        ], spacing=16, scroll=ft.ScrollMode.AUTO, expand=True)

    # ---------------- Partitions ----------------
    def show_partitions(self):
        image = ft.TextField(label=self.t("partitions.image"), expand=True)
        out_dir = ft.TextField(label="Pasta de saída (extração)", expand=True, value=str((self.current_project.work_dir / "extracted") if self.current_project else ""))
        fs = ft.Dropdown(label=self.t("partitions.fs"), width=220, value="erofs", options=[ft.dropdown.Option("erofs"), ft.dropdown.Option("ext4"), ft.dropdown.Option("f2fs")])
        source_dir = ft.TextField(label="Pasta de origem (repack)", expand=True)
        out_img = ft.TextField(label="Imagem de saída", expand=True)

        async def pick_img(_):
            def on_pick(e: ft.FilePickerResultEvent):
                if e.files:
                    image.value = e.files[0].path
                    detected = self.partitions.detect_fs(image.value)
                    if detected in ("erofs", "ext4", "f2fs"):
                        fs.value = detected
                    self.page.update()
            self.file_picker.on_result = on_pick
            await self.file_picker.pick_files(allow_multiple=False)

        async def pick_src_dir(_):
            def on_pick(e: ft.FilePickerResultEvent):
                if e.path:
                    source_dir.value = e.path
                    self.page.update()
            self.dir_picker.on_result = on_pick
            await self.dir_picker.get_directory_path()

        def do_extract(_):
            if not image.value or not out_dir.value:
                self.toast("Informe imagem e pasta de saída.")
                return
            self.set_status("Extraindo partição...")
            self.run_bg(lambda: self.partitions.extract_partition(image.value, out_dir.value), done=lambda r, err: (self.toast(f"Erro: {err}") if err else self.toast("Partição extraída.")))

        def do_repack(_):
            if not source_dir.value or not out_img.value:
                self.toast("Informe pasta de origem e imagem de saída.")
                return
            self.set_status("Reempacotando partição...")
            label = Path(source_dir.value).name
            self.run_bg(lambda: self.partitions.repack_partition(source_dir.value, out_img.value, fs=fs.value or "erofs", label=label),
                        done=lambda r, err: (self.toast(f"Erro: {err}") if err else self.toast("Partição reempacotada.")))

        self.content_area.content = ft.Column([
            ft.Text(self.t("partitions.title"), size=28, weight=ft.FontWeight.BOLD),
            card(ft.Column([
                ft.Text("Extrair imagem", weight=ft.FontWeight.BOLD),
                ft.Row([image, ft.IconButton(ft.Icons.FOLDER_OPEN, on_click=pick_img)]),
                out_dir,
                ft.Row([fs, ft.Button(self.t("partitions.extract"), bgcolor=ACCENT, color="white", on_click=do_extract)], spacing=10),
            ], spacing=10)),
            card(ft.Column([
                ft.Text("Reempacotar", weight=ft.FontWeight.BOLD),
                ft.Row([source_dir, ft.IconButton(ft.Icons.FOLDER, on_click=pick_src_dir)]),
                out_img,
                ft.Button(self.t("partitions.repack"), bgcolor=ACCENT, color="white", on_click=do_repack),
            ], spacing=10)),
        ], spacing=16, scroll=ft.ScrollMode.AUTO, expand=True)

    # ---------------- Boot ----------------
    def show_boot(self):
        boot_img = ft.TextField(label=self.t("boot.image"), expand=True)
        unpack_dir = ft.TextField(label="Pasta de unpack", expand=True, value=str((self.current_project.work_dir / "boot_unpacked") if self.current_project else ""))
        out_img = ft.TextField(label="Imagem de saída (repack)", expand=True, value=str((self.current_project.output_dir / "new-boot.img") if self.current_project else ""))

        async def pick_boot(_):
            def on_pick(e: ft.FilePickerResultEvent):
                if e.files:
                    boot_img.value = e.files[0].path
                    self.page.update()
            self.file_picker.on_result = on_pick
            await self.file_picker.pick_files(allow_multiple=False)

        def do_unpack(_):
            if not boot_img.value or not unpack_dir.value:
                self.toast("Informe imagem e pasta de unpack.")
                return
            self.run_bg(lambda: self.boot.unpack(boot_img.value, unpack_dir.value), done=lambda r, err: self.toast(f"Erro: {err}") if err else self.toast("Boot desempacotado."))

        def do_repack(_):
            if not unpack_dir.value or not out_img.value:
                self.toast("Informe pasta de unpack e imagem de saída.")
                return
            self.run_bg(lambda: self.boot.repack(unpack_dir.value, out_img.value), done=lambda r, err: self.toast(f"Erro: {err}") if err else self.toast("Boot reempacotado."))

        def do_patch(_):
            if not unpack_dir.value:
                self.toast("Informe a pasta de unpack (ramdisk).")
                return
            def work():
                fstabs = self.boot.find_fstab_files(unpack_dir.value)
                if not fstabs:
                    raise RuntimeError("Nenhum fstab encontrado na pasta de unpack.")
                results = [self.boot.patch_fstab_remove_verity(f) for f in fstabs]
                return results
            self.run_bg(work, done=lambda r, err: self.toast(f"Erro: {err}") if err else self.toast(f"fstab patch aplicado ({len(r)} arquivo(s))."))

        self.content_area.content = ft.Column([
            ft.Text(self.t("boot.title"), size=28, weight=ft.FontWeight.BOLD),
            card(ft.Column([
                ft.Row([boot_img, ft.IconButton(ft.Icons.FOLDER_OPEN, on_click=pick_boot)]),
                unpack_dir,
                out_img,
                ft.Row([
                    ft.Button(self.t("boot.unpack"), bgcolor=ACCENT, color="white", on_click=do_unpack),
                    ft.Button(self.t("boot.repack"), on_click=do_repack),
                    ft.OutlinedButton(self.t("boot.patch_verity"), on_click=do_patch),
                ], spacing=10, wrap=True),
            ], spacing=10)),
            card(ft.Text("Usa magiskboot para unpack/repack. O patch de fstab remove flags comuns de AVB/dm-verity/forceencrypt (com backup .bak).", color=MUTED)),
        ], spacing=16, scroll=ft.ScrollMode.AUTO, expand=True)

    # ---------------- Debloater ----------------
    def show_debloater(self):
        system_root = ft.TextField(label="Pasta do sistema extraído (ex: work/system)", expand=True,
                                   value=str((self.current_project.work_dir / "system") if self.current_project else ""))
        category = ft.Dropdown(label=self.t("debloater.category"), width=300, options=[ft.dropdown.Option(c) for c in self.debloater.categories()], value=self.debloater.categories()[0])
        pkg_list = ft.Column(spacing=4, scroll=ft.ScrollMode.AUTO, height=260)
        checks: list[ft.Checkbox] = []

        def load_entries(_=None):
            pkg_list.controls.clear()
            checks.clear()
            for pkg in self.debloater.entries(category.value or ""):
                cb = ft.Checkbox(label=pkg, value=False)
                checks.append(cb)
                pkg_list.controls.append(cb)
            self.page.update()

        def remove_selected(_):
            if not system_root.value:
                self.toast("Informe a pasta do sistema extraído.")
                return
            selected = [c.label for c in checks if c.value]
            if not selected:
                self.toast("Selecione ao menos um pacote.")
                return
            backup = Path(system_root.value).parent / "debloat_backup"
            self.run_bg(lambda: self.debloater.remove_packages(system_root.value, selected, backup_dir=backup),
                        done=lambda r, err: self.toast(f"Erro: {err}") if err else self.toast(f"Removidos: {len(r['removed'])} | Não encontrados: {len(r['not_found'])}"))

        category.on_select = load_entries
        load_entries()

        self.content_area.content = ft.Column([
            ft.Text(self.t("debloater.title"), size=28, weight=ft.FontWeight.BOLD),
            card(ft.Column([
                system_root,
                ft.Row([category, ft.OutlinedButton(self.t("debloater.scan"), on_click=load_entries)], spacing=10),
                ft.Container(bgcolor="#111111", border_radius=8, padding=10, content=pkg_list),
                ft.Button(self.t("debloater.remove"), bgcolor=ACCENT, color="white", on_click=remove_selected),
            ], spacing=10)),
            card(ft.Text("Catálogo inicial: Google, Samsung, Xiaomi/MIUI e Facebook. Antes de remover, um backup é salvo em debloat_backup/.", color=MUTED)),
        ], spacing=16, scroll=ft.ScrollMode.AUTO, expand=True)

    # ---------------- Builder ----------------
    def show_builder(self):
        images_field = ft.TextField(label="Imagens para incluir (uma por linha)", multiline=True, min_lines=4, max_lines=8,
                                    value=str((self.current_project.work_dir) if self.current_project else ""))
        out_zip = ft.TextField(label="Saída ZIP flashável", expand=True, value=str((self.current_project.output_dir / "IkarioROM-flashable.zip") if self.current_project else ""))
        out_tar = ft.TextField(label="Saída TAR (Odin)", expand=True, value=str((self.current_project.output_dir / "IkarioROM.tar") if self.current_project else ""))

        def collect_lines():
            return [l.strip() for l in (images_field.value or "").splitlines() if l.strip()]

        def do_zip(_):
            imgs = collect_lines()
            if not imgs:
                self.toast("Informe ao menos uma imagem/caminho.")
                return
            self.run_bg(lambda: self.builder.build_flashable_zip(out_zip.value, imgs), done=lambda r, err: self.toast(f"Erro: {err}") if err else self.toast("ZIP flashável gerado."))

        def do_tar(_):
            imgs = collect_lines()
            if not imgs:
                self.toast("Informe ao menos um arquivo.")
                return
            self.run_bg(lambda: self.builder.build_tar(out_tar.value, imgs), done=lambda r, err: self.toast(f"Erro: {err}") if err else self.toast("TAR gerado."))

        self.content_area.content = ft.Column([
            ft.Text(self.t("builder.title"), size=28, weight=ft.FontWeight.BOLD),
            card(ft.Column([
                images_field,
                out_zip,
                ft.Row([ft.Button(self.t("builder.build_zip"), bgcolor=ACCENT, color="white", on_click=do_zip)], spacing=10),
                out_tar,
                ft.Row([ft.OutlinedButton(self.t("builder.build_tar"), on_click=do_tar)], spacing=10),
            ], spacing=10)),
            card(ft.Text("O ZIP gerado inclui META-INF com updater-script dinâmico e um update-binary placeholder (substitua por um binário compatível com o dispositivo). Super.img pode ser reempacotado via módulo core/partition.", color=MUTED)),
        ], spacing=16, scroll=ft.ScrollMode.AUTO, expand=True)

    # ---------------- Settings ----------------
    def show_settings(self):
        lang = ft.Dropdown(label=self.t("settings.language"), width=220, value=self.i18n.locale,
                           options=[ft.dropdown.Option("pt_BR"), ft.dropdown.Option("en_US"), ft.dropdown.Option("es_ES")])
        info = ft.Text(f"Plataforma detectada: {get_platform_key()}", color=MUTED)
        table = ft.DataTable(columns=[
            ft.DataColumn(ft.Text("Ferramenta")),
            ft.DataColumn(ft.Text("Status")),
            ft.DataColumn(ft.Text("Origem")),
            ft.DataColumn(ft.Text("Caminho")),
        ], rows=[])

        def refresh_bins(_=None):
            table.rows.clear()
            for s in self.binaries.status_all():
                status = "OK" if s.exists else "Faltando"
                color = "#6EE7A8" if s.exists else "#FCA5A5"
                table.rows.append(ft.DataRow(cells=[
                    ft.DataCell(ft.Text(s.name)),
                    ft.DataCell(ft.Text(status, color=color)),
                    ft.DataCell(ft.Text(s.source)),
                    ft.DataCell(ft.Text(str(s.path) if s.path else "-", size=11, selectable=True)),
                ]))
            self.page.update()

        def change_lang(_):
            self.i18n.load(lang.value)
            self.toast("Idioma alterado. Reabra a página para aplicar em todos os rótulos.")
            refresh_bins()

        lang.on_select = change_lang
        refresh_bins()

        manifest_hint = str(self.binaries.base_dir / "manifest.json")
        self.content_area.content = ft.Column([
            ft.Text(self.t("settings.title"), size=28, weight=ft.FontWeight.BOLD),
            card(ft.Column([lang, info], spacing=10)),
            card(ft.Column([
                ft.Row([ft.Text(self.t("settings.binaries"), weight=ft.FontWeight.BOLD), ft.OutlinedButton(self.t("settings.check"), on_click=refresh_bins)], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
                ft.Container(content=ft.Column([table], scroll=ft.ScrollMode.AUTO), height=320),
                ft.Text(f"Manifesto opcional para download: {manifest_hint}", size=11, color=MUTED),
                ft.Text("Coloque os binários em binaries/windows, binaries/linux_x64 ou binaries/android_arm64.", size=11, color=MUTED),
            ], spacing=10)),
        ], spacing=16, scroll=ft.ScrollMode.AUTO, expand=True)


def main(page: ft.Page):
    ensure_app_dirs()
    IkarioApp(page)
