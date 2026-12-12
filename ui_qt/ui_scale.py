"""Zoom da interface (80%–200%) e fonte base em tempo real.

``UiScaleManager`` guarda a preferência do usuário em ``QSettings``
(mesma loja ``UKA``/``UKA Kitchen`` do restante da UI), escala as métricas
em ``px`` do QSS ativo (temas Material e Cyber) e aplica a fonte global do
``QApplication``. Atalhos: Ctrl++ / Ctrl+=, Ctrl+- e Ctrl+0.
"""
from __future__ import annotations

import re
from typing import Optional

from PySide6.QtCore import QObject, QSettings, Qt, Signal
from PySide6.QtGui import QFont, QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication, QWidget

ZOOM_PRESETS = (80, 90, 100, 110, 125, 150, 175, 200)

_SINGLE_VALUE_PROPS = ("font-size", "min-height", "max-height")


class UiScaleManager(QObject):
    """Gerencia o zoom (80%–200%) e a fonte (família/tamanho base) da UI."""

    scale_changed = Signal(int, int, str)  # zoom_percent, base_font_pt, font_family

    MIN_ZOOM = 80
    MAX_ZOOM = 200
    STEP_ZOOM = 10
    MIN_FONT_PT = 8
    MAX_FONT_PT = 20

    def __init__(
        self,
        app: QApplication,
        parent: Optional[QObject] = None,
        settings: Optional[QSettings] = None,
    ):
        super().__init__(parent)
        self.app = app
        self.settings = settings or QSettings("UKA", "UKA Kitchen")
        self.zoom_percent: int = self._settings_int("ui/zoom_percent", 100)
        self.base_font_pt: int = self._settings_int("ui/base_font_pt", 10)
        self.font_family: str = str(self.settings.value("ui/font_family", "") or "")
        self._raw_qss: str = ""

    def _settings_int(self, key: str, default: int) -> int:
        try:
            return int(self.settings.value(key, default))
        except (TypeError, ValueError):
            return default

    # ---------------- stylesheet ----------------
    def set_base_stylesheet(self, qss_text: str) -> None:
        """Registra o QSS bruto do tema ativo e reaplica com a escala atual."""
        self._raw_qss = qss_text or ""
        self.apply()

    def bind_shortcuts(self, window: QWidget) -> None:
        """Ativa Ctrl++ / Ctrl+= (aumentar), Ctrl+- (diminuir) e Ctrl+0 (resetar)."""
        for seq in ("Ctrl++", "Ctrl+="):
            sc_in = QShortcut(QKeySequence(seq), window)
            sc_in.setContext(Qt.ShortcutContext.ApplicationShortcut)
            sc_in.activated.connect(self.zoom_in)
        sc_out = QShortcut(QKeySequence("Ctrl+-"), window)
        sc_out.setContext(Qt.ShortcutContext.ApplicationShortcut)
        sc_out.activated.connect(self.zoom_out)
        sc_reset = QShortcut(QKeySequence("Ctrl+0"), window)
        sc_reset.setContext(Qt.ShortcutContext.ApplicationShortcut)
        sc_reset.activated.connect(self.reset_zoom)

    # ---------------- zoom/fonte ----------------
    def zoom_in(self) -> None:
        self.set_zoom(self.zoom_percent + self.STEP_ZOOM)

    def zoom_out(self) -> None:
        self.set_zoom(self.zoom_percent - self.STEP_ZOOM)

    def reset_zoom(self) -> None:
        self.set_zoom(100)

    def set_zoom(self, percent: int) -> None:
        clamped = max(self.MIN_ZOOM, min(self.MAX_ZOOM, int(percent)))
        self.zoom_percent = clamped
        self.settings.setValue("ui/zoom_percent", self.zoom_percent)
        self.apply()

    def set_font(self, family: Optional[str] = None, base_pt: Optional[int] = None) -> None:
        if family is not None:
            self.font_family = family or ""
            self.settings.setValue("ui/font_family", self.font_family)
        if base_pt is not None:
            self.base_font_pt = max(self.MIN_FONT_PT, min(self.MAX_FONT_PT, int(base_pt)))
            self.settings.setValue("ui/base_font_pt", self.base_font_pt)
        self.apply()

    def apply(self) -> None:
        """Aplica fonte global + QSS escalado e emite ``scale_changed``."""
        factor = self.zoom_percent / 100.0
        scaled_pt = max(7, round(self.base_font_pt * factor))
        if self.font_family:
            font = QFont(self.font_family, scaled_pt)
        else:
            from . import theme

            font = theme.font(scaled_pt)
        self.app.setFont(font)
        if self._raw_qss:
            self.app.setStyleSheet(self._scale_qss_metrics(self._raw_qss, factor))
        # Geometrias calculadas com a fonte antiga ficam cacheadas (rótulos
        # sobrepostos em zoom alto); força recálculo em cascata.
        try:
            for widget in self.app.allWidgets():
                widget.updateGeometry()
                widget.update()
        except Exception:
            pass
        self.scale_changed.emit(self.zoom_percent, self.base_font_pt, self.font_family)

    # ---------------- QSS ----------------
    @staticmethod
    def _scale_qss_metrics(qss: str, factor: float) -> str:
        """Escala valores em px de font-size/min-height/max-height/padding/border-radius."""
        if factor == 1.0:
            return qss

        def scaled_px(value: str) -> str:
            return f"{max(1, round(int(value) * factor))}px"

        # Propriedades de valor único.
        single = re.compile(
            r"((?:font-size|min-height|max-height))\s*:\s*(\d+)px"
        )
        qss = single.sub(lambda m: f"{m.group(1)}: {scaled_px(m.group(2))}", qss)

        # padding/border-radius podem ter 1–4 valores ("2px 8px", "0 5px", ...).
        def scale_list(match: re.Match) -> str:
            prop, values = match.group(1), match.group(2)
            parts = re.findall(r"\d+px|0", values)
            scaled = " ".join(scaled_px(p[:-2]) if p.endswith("px") else p for p in parts)
            return f"{prop}: {scaled};"

        multi = re.compile(r"((?:padding|border-radius))\s*:\s*([0-9a-zA-Z\s%]+);")
        qss = multi.sub(
            lambda m: scale_list(m) if "px" in m.group(2) else m.group(0), qss
        )
        return qss
