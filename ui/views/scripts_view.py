"""Script Manager estilo CRB: lista e executa scripts do projeto.

Os scripts ficam em `scripts/` (ou `plugins/`). O cabeçalho reconhecido é:

    # Script Name: Meu script
    # Description: O que ele faz
    # Author: ...
    # Version: ...

A execução acontece em thread, dentro da pasta do projeto ativo, com as
variáveis de ambiente CRB_PROJECT / CRB_PROJECT_DIR / CRB_APP_ROOT /
CRB_SCRIPTS_DIR (compatíveis com o CRB Kitchen 4.x).
"""
from __future__ import annotations

import os
import subprocess
import threading
from pathlib import Path
from typing import Dict, List

import flet as ft

from ui.state import AppState
from ui.theme import ACCENT, MUTED, SUCCESS, ERROR, card, input_field, page_title, primary_button, scroll_column, section_title
from ui.views.base_view import BaseView


def _parse_header(path: Path) -> Dict[str, str]:
    meta: Dict[str, str] = {}
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                if not line.lstrip().startswith("#"):
                    break
                text = line.lstrip("# ").strip()
                if ":" not in text:
                    continue
                key, value = text.split(":", 1)
                key = key.strip().lower().replace(" ", "_")
                if key in ("script_name", "description", "author", "version"):
                    meta[key] = value.strip()
    except Exception:
        pass
    return meta


class ScriptsView(BaseView):
    view_key = "scripts"

    def build(self) -> ft.Control:
        t = self.t
        state = self.state
        project = state.current_project
        listing = ft.Column(spacing=8)
        status = ft.Text("", color=MUTED, size=12, selectable=True)
        script_dir = input_field(
            t("crb.scripts_dir"),
            value="scripts",
            width=260,
        )

        def scripts_in(folder: Path) -> List[Path]:
            if not folder.exists():
                return []
            return sorted([p for p in folder.glob("*.sh") if p.is_file()])

        def run_via_bg(path: Path) -> None:
            if not project:
                state.toast(t("crb.select_project_first"))
                return
            status.value = f"{t('crb.running')}: {path.name}"
            state.log_line(f"[..] {t('crb.running')}: {path.name}")
            state.set_progress(0.2)

            def work():
                env = os.environ.copy()
                env.update({
                    "CRB_PROJECT": project.name,
                    "CRB_PROJECT_DIR": str(project.dir),
                    "CRB_APP_ROOT": str(Path(__file__).resolve().parent.parent.parent),
                    "CRB_SCRIPTS_DIR": str((Path(script_dir.value or "scripts")).resolve()),
                })
                return subprocess.run(
                    ["bash", str(path.resolve())],
                    cwd=str(project.dir),
                    env=env,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    timeout=600,
                )

            def done(proc, err):
                state.set_progress(1.0 if not err else 0.0)
                if err:
                    state.log_line(f"[ERRO] {err}", 40)
                    status.value = str(err)
                    state.safe_update()
                    return
                for line in (proc.stdout or "").splitlines():
                    if line.strip().upper().startswith("ERROR"):
                        state.log_line(line, 40)
                    elif line.strip():
                        state.log_line(line)
                state.log_line(f"[OK] {path.name} ({t('crb.finished')})")
                status.value = f"{path.name}: {t('crb.finished')}"
                state.safe_update()

            self.run_bg(work, done=done)

        def refresh(_=None):
            listing.controls.clear()
            folder = Path(script_dir.value or "scripts")
            scripts = scripts_in(folder)
            if not scripts:
                listing.controls.append(ft.Text(t("crb.no_scripts"), color=MUTED, size=12))
            for path in scripts:
                meta = _parse_header(path)
                name = meta.get("script_name") or path.stem
                desc = meta.get("description") or ""
                accent = meta.get("author") or ""
                version = meta.get("version") or ""
                subtitle_parts = [p for p in (desc, accent, version) if p]
                listing.controls.append(
                    card(ft.Row([
                        ft.Column([
                            ft.Text(name, color=ACCENT, weight=ft.FontWeight.BOLD, size=13),
                            ft.Text(" | ".join(subtitle_parts) or path.name, color=MUTED, size=11, selectable=True),
                        ], expand=True, spacing=2),
                        primary_button(t("crb.run"), lambda _e, p=path: run_via_bg(p), icon=ft.Icons.PLAY_ARROW),
                    ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN, wrap=True))
                )
            state.safe_update()

        refresh()

        return scroll_column([
            page_title(t("crb.script_manager")),
            card(ft.Column([
                section_title(t("crb.scripts_dir")),
                ft.Row([script_dir, ft.IconButton(ft.Icons.FOLDER_OPEN, on_click=self.browse_dir(script_dir), tooltip=t("common.browse"))], wrap=True),
                primary_button(t("common.refresh"), refresh, icon=ft.Icons.REFRESH),
            ], spacing=8)),
            card(ft.Column([
                section_title(t("crb.scripts")),
                listing,
                status,
            ], spacing=10)),
        ])
