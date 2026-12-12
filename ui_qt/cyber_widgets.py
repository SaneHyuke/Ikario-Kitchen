"""Widgets HUD Cyberpunk Neon: medidores circulares e matriz visual do super.img.

``CircularHudGauge`` desenha um anel neon via QPainter.
``SuperMatrixVisualizer`` desenha a barra segmentada proporcional das partições
dynamicas — alimentada com dados reais via :meth:`SuperMatrixVisualizer.set_data`
(ex.: saida de ``SuperManager.inspect()``), sem valores fixos de exemplo.
"""
from __future__ import annotations

import re
from typing import List, Optional, Sequence, Tuple

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QVBoxLayout, QWidget

# Cores neon por particao dinamica (sem sufixo de slot _a/_b).
PARTITION_COLORS = {
    "system": "#00F0FF",
    "vendor": "#0EA5E9",
    "product": "#A855F7",
    "system_ext": "#10B981",
    "odm": "#F59E0B",
    "userdata": "#F472B6",
    "boot": "#FBBF24",
    "vendor_boot": "#FDE68A",
    "dtbo": "#2DD4BF",
}
FREE_SPACE_COLOR = "#1B2B3C"
DEFAULT_COLOR = "#38BDF8"


def partition_color(name: str) -> str:
    key = re.sub(r"_[ab]$", "", name.strip().lower())
    return PARTITION_COLORS.get(key, DEFAULT_COLOR)


def _human(size: int) -> str:
    value = float(size)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return f"{value:.2f} {unit}" if unit != "B" else f"{int(value)} B"
        value /= 1024
    return f"{value:.2f} TB"


class CircularHudGauge(QWidget):
    """Medidor circular neon estilo HUD (ex.: 68% Super Capacity / 24/24 Binaries)."""

    def __init__(
        self,
        title: str,
        subtitle: str,
        center_text: str,
        percent: int,
        accent_hex: str = "#00F0FF",
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.title = title
        self.subtitle = subtitle
        self.center_text = center_text
        self.percent = max(0, min(100, int(percent)))
        self.accent = QColor(accent_hex)
        self.setMinimumHeight(82)
        self.setMaximumHeight(96)

    def set_value(self, percent: int, center_text: str, subtitle: Optional[str] = None) -> None:
        self.percent = max(0, min(100, int(percent)))
        self.center_text = center_text
        if subtitle is not None:
            self.subtitle = subtitle
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt override
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        ring_size = 62
        ring_rect = QRectF(8, (self.height() - ring_size) / 2, ring_size, ring_size)

        bg_pen = QPen(QColor("#162C40"), 6)
        bg_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(bg_pen)
        painter.drawArc(ring_rect, 0, 360 * 16)

        fg_pen = QPen(self.accent, 6)
        fg_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(fg_pen)
        span = int(-360 * (self.percent / 100.0) * 16)
        painter.drawArc(ring_rect, 90 * 16, span)

        painter.setPen(QColor("#E6F4FF"))
        font = QFont("JetBrains Mono", 10)
        font.setWeight(QFont.Weight.Bold)
        painter.setFont(font)
        painter.drawText(ring_rect, Qt.AlignmentFlag.AlignCenter, self.center_text)

        text_x = 82
        painter.setPen(self.accent)
        painter.setFont(QFont("JetBrains Mono", 10, QFont.Weight.Bold))
        painter.drawText(text_x, 30, self.title)

        painter.setPen(QColor("#7A94B0"))
        painter.setFont(QFont("JetBrains Mono", 9))
        painter.drawText(text_x, 48, self.subtitle)


class _MatrixBarCanvas(QWidget):
    """Barra segmentada proporcional; blocos = [(rotulo_curto, tamanho_bytes, cor_hex)]."""

    def __init__(self, parent: Optional[QWidget] = None):
        super().__init__(parent)
        self.blocks: List[Tuple[str, int, str]] = []

    def set_blocks(self, blocks: Sequence[Tuple[str, int, str]]) -> None:
        self.blocks = list(blocks)
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt override
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        total = sum(size for _label, size, _color in self.blocks)
        if total <= 0:
            painter.setPen(QColor("#6B88A6"))
            painter.setFont(QFont("JetBrains Mono", 10))
            painter.drawText(
                self.rect(), Qt.AlignmentFlag.AlignCenter,
                "SEM DADOS // INSPECIONE UM SUPER.IMG",
            )
            return

        total_w = max(self.width() - 4, 1)
        h = self.height() - 4
        x = 2.0
        for label, size, color_hex in self.blocks:
            w = max(10.0, total_w * (size / total))
            if x + w > self.width() - 2:
                w = max(8.0, (self.width() - 2) - x)
            rect = QRectF(x, 2, max(w - 3, 2), h)
            fill = QColor(color_hex)
            fill.setAlpha(55 if color_hex != FREE_SPACE_COLOR else 110)
            painter.setBrush(fill)
            painter.setPen(QPen(QColor(color_hex), 1.3))
            painter.drawRoundedRect(rect, 4, 4)
            if w > 72:
                painter.setPen(QColor("#E6F4FF"))
                font = QFont("JetBrains Mono", 8)
                font.setWeight(QFont.Weight.Bold)
                painter.setFont(font)
                painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)
            x += w


class SuperMatrixVisualizer(QFrame):
    """Visualizador grafico em blocos das particoes dentro do super.img.

    Alimente com :meth:`set_data` a partir de ``SuperManager.inspect()``:
    ``partitions=[(nome, tamanho_bytes), ...]`` e ``total_bytes`` = tamanho
    do dispositivo ``super`` (lpdump). O restante vira FREE SPACE.
    """

    def __init__(
        self,
        title: str = "DYNAMIC PARTITION VISUALIZER // SUPER.IMG MATRIX",
        parent: Optional[QWidget] = None,
    ):
        super().__init__(parent)
        self.setObjectName("Card")
        self._title = title
        self._blocks: List[Tuple[str, int, str]] = []
        self._build_ui()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(6)

        header = QHBoxLayout()
        title = QLabel(self._title)
        title.setObjectName("SectionTitle")
        self.meta_lbl = QLabel("")
        self.meta_lbl.setObjectName("Muted")
        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(self.meta_lbl)
        layout.addLayout(header)

        self.bar_canvas = _MatrixBarCanvas()
        self.bar_canvas.setFixedHeight(46)
        layout.addWidget(self.bar_canvas)

    def set_data(
        self,
        partitions: Sequence[Tuple[str, int]],
        total_bytes: Optional[int] = None,
        meta_text: str = "",
    ) -> None:
        """Atualiza a matriz com particoes reais (nome, tamanho) e total do super."""
        blocks: List[Tuple[str, int, str]] = []
        used = 0
        for name, size in partitions:
            size = int(size or 0)
            if size <= 0 or not str(name).strip():
                continue
            used += size
            blocks.append((str(name).upper(), size, partition_color(str(name))))
        total = int(total_bytes) if total_bytes else used
        free = max(total - used, 0)
        if total > 0 and free > 0:
            blocks.append(("FREE SPACE", free, FREE_SPACE_COLOR))
        self._blocks = blocks
        self.bar_canvas.set_blocks(blocks)
        if meta_text:
            self.meta_lbl.setText(meta_text)
        elif total > 0:
            self.meta_lbl.setText(f"ALLOCATED: {_human(used)} / {_human(total)}")
        else:
            self.meta_lbl.setText("")

    def clear_data(self) -> None:
        self.set_data([], None, meta_text="")
