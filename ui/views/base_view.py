"""Classe base para as views (threads, FilePicker e helpers comuns)."""
from __future__ import annotations

import threading
from abc import ABC, abstractmethod
from typing import Any, Callable, Optional

import flet as ft

from ui.state import AppState


class BaseView(ABC):
    """Contrato mínimo de uma view conectada ao AppState."""

    view_key: str = ""

    def __init__(self, state: AppState):
        self.state = state

    # ---------------- i18n ----------------
    def t(self, key: str, **kwargs) -> str:
        return self.state.t(key, **kwargs)

    # ---------------- ciclo de vida ----------------
    @abstractmethod
    def build(self) -> ft.Control:
        """Constrói o conteúdo da view."""

    def on_show(self) -> None:
        """Chamado sempre que a view é exibida (sobrescreva se necessário)."""

    def refresh(self) -> None:
        """Reconstrói o conteúdo atual (após criar/excluir projeto, por exemplo)."""
        self.state.rebuild_view()

    # ---------------- threads ----------------
    def run_bg(self, fn: Callable, *args, done: Optional[Callable] = None, **kwargs) -> None:
        """Executa uma função do core em thread daemon; nunca bloqueia a UI."""

        def worker():
            try:
                result = fn(*args, **kwargs)
                if done:
                    done(result, None)
            except Exception as exc:
                self.state.log_line(f"Erro: {exc}", 40)
                if done:
                    done(None, exc)

        threading.Thread(target=worker, daemon=True).start()

    def done_ok(self, message_key: str, **fmt) -> Callable:
        """Callback padrão de sucesso para run_bg."""

        def _done(result, error):
            if error:
                self.state.toast(str(error))
                return
            self.state.set_status(self.t(message_key, **fmt))
            self.state.toast(self.t(message_key, **fmt))

        return _done

    def done_error(self, result, error) -> None:
        """Callback padrão de falha para run_bg."""
        if error:
            self.state.toast(str(error))

    # ---------------- FilePicker (services) ----------------
    async def pick_file(self, callback: Optional[Callable[[str], Any]] = None, **kwargs) -> Optional[str]:
        picker: Optional[ft.FilePicker] = self.state.pickers.get("file")
        if picker is None:
            self.state.toast(self.t("common.picker_unavailable"))
            return None
        files = await picker.pick_files(allow_multiple=bool(kwargs.pop("allow_multiple", False)), **kwargs)
        if not files:
            return None
        path = files[0].path
        if callback and path:
            callback(path)
        return path

    async def pick_dir(self, callback: Optional[Callable[[str], Any]] = None, **kwargs) -> Optional[str]:
        picker: Optional[ft.FilePicker] = self.state.pickers.get("dir")
        if picker is None:
            self.state.toast(self.t("common.picker_unavailable"))
            return None
        path = await picker.get_directory_path(**kwargs)
        if not path:
            return None
        if callback:
            callback(path)
        return path

    async def save_file(self, callback: Optional[Callable[[str], Any]] = None, **kwargs) -> Optional[str]:
        picker: Optional[ft.FilePicker] = self.state.pickers.get("save")
        if picker is None:
            self.state.toast(self.t("common.picker_unavailable"))
            return None
        path = await picker.save_file(**kwargs)
        if not path:
            return None
        if callback:
            callback(path)
        return path

    def browse_file(self, field: ft.TextField, **kwargs) -> Callable:
        """Cria um handler async que preenche um TextField com o arquivo escolhido."""

        async def _pick(e):
            def _set(path: str):
                field.value = path
                self.state.safe_update()

            await self.pick_file(callback=_set, **kwargs)

        return _pick

    def browse_dir(self, field: ft.TextField, **kwargs) -> Callable:
        """Cria um handler async que preenche um TextField com a pasta escolhida."""

        async def _pick(e):
            def _set(path: str):
                field.value = path
                self.state.safe_update()

            await self.pick_dir(callback=_set, **kwargs)

        return _pick
