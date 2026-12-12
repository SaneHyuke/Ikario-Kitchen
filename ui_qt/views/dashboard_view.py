"""Project workbench inspired by firmware tree and inspector workflows."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget, QHeaderView, QPushButton,
)

from .. import theme
from ..cyber_widgets import CircularHudGauge
from ..widgets import Card, SectionHeader, hint, human_size, table_item
from .base_view import BaseView


class DashboardView(BaseView):
    """ROM overview with an image list and an always-visible item inspector."""

    view_key = "dashboard"
    navigate_requested = Signal(str)
    new_project_requested = Signal()

    def __init__(self, state, parent: Optional[QWidget] = None):
        super().__init__(state, parent)
        self._image_paths: list[Path] = []
        self._build()
        self.state.projects_changed.connect(self.refresh)
        self.state.project_changed.connect(self.refresh)
        self.state.binaries_changed.connect(self.refresh)
        self.refresh()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(22, 18, 22, 16)
        root.setSpacing(12)

        heading = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        self.title = QLabel("Visão geral da ROM")
        self.title.setObjectName("WorkbenchTitle")
        title_col.addWidget(self.title)
        self.subtitle = QLabel("Selecione uma imagem para consultar detalhes e continuar o trabalho.")
        self.subtitle.setObjectName("WorkbenchSubtitle")
        title_col.addWidget(self.subtitle)
        heading.addLayout(title_col, 1)
        self.new_button = theme.make_button("Novo projeto", "outlined", "+")
        self.new_button.clicked.connect(self.new_project_requested.emit)
        heading.addWidget(self.new_button)
        root.addLayout(heading)

        status = QHBoxLayout()
        self.project_chip = self._status_chip("PROJETO", "Nenhum")
        self.count_chip = self._status_chip("IMAGENS", "0")
        self.size_chip = self._status_chip("TAMANHO TOTAL", "0 B")
        status.addWidget(self.project_chip, 1)
        status.addWidget(self.count_chip, 1)
        status.addWidget(self.size_chip, 1)
        gauge_card = Card(padding=6)
        self.bin_gauge = CircularHudGauge("BINÁRIOS", "—", "0/24", 0, theme.SUCCESS)
        gauge_card.add(self.bin_gauge)
        status.addWidget(gauge_card, 1)
        self.import_button = theme.make_button("Importar firmware", "filled", "⇧")
        self.import_button.clicked.connect(lambda: self.navigate_requested.emit("extract"))
        status.addWidget(self.import_button)
        root.addLayout(status)

        workflow = QFrame()
        workflow.setObjectName("WorkflowStrip")
        steps = QHBoxLayout(workflow)
        steps.setContentsMargins(10, 8, 10, 8)
        steps.setSpacing(6)
        steps.addWidget(self._workflow_step("01  EXTRAIR", "Firmware original", "extract"))
        steps.addWidget(self._workflow_arrow())
        steps.addWidget(self._workflow_step("02  EDITAR", "Arquivos e partições", "partitions"))
        steps.addWidget(self._workflow_arrow())
        steps.addWidget(self._workflow_step("03  COMPILAR", "Imagens de saída", "build"))
        steps.addWidget(self._workflow_arrow())
        compare = self._workflow_step("04  COMPARAR", "Ainda não disponível", "")
        compare.setEnabled(False)
        steps.addWidget(compare)
        steps.addWidget(self._workflow_arrow())
        steps.addWidget(self._workflow_step("05  EMPACOTAR", "ZIP / TAR", "build"))
        root.addWidget(workflow)

        body = QHBoxLayout()
        body.setSpacing(12)
        list_card = Card(padding=12, role="WorkbenchPanel")
        toolbar = QHBoxLayout()
        toolbar.addWidget(SectionHeader("Imagens do projeto", glyph="▤"), 1)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filtrar imagens…")
        self.search.setMaximumWidth(220)
        self.search.textChanged.connect(self._filter_rows)
        toolbar.addWidget(self.search)
        list_card.add_layout(toolbar)

        self.table = QTableWidget(0, 4)
        self.table.setObjectName("WorkbenchTable")
        self.table.setHorizontalHeaderLabels(["Imagem", "Local", "Tamanho", "Estado"])
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(38)
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setShowGrid(False)
        self.table.setAlternatingRowColors(True)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeMode.ResizeToContents)
        self.table.itemSelectionChanged.connect(self._show_selection)
        list_card.add(self.table, 1)
        body.addWidget(list_card, 1)

        self.inspector = QFrame()
        self.inspector.setObjectName("WorkbenchInspector")
        self.inspector.setMinimumWidth(260)
        self.inspector.setMaximumWidth(320)
        detail = QVBoxLayout(self.inspector)
        detail.setContentsMargins(16, 16, 16, 16)
        detail.setSpacing(10)
        detail.addWidget(SectionHeader("Inspetor", "Detalhes da imagem selecionada", "◈"))
        self.selection_name = QLabel("Nenhuma imagem selecionada")
        self.selection_name.setObjectName("InspectorTitle")
        self.selection_name.setWordWrap(True)
        detail.addWidget(self.selection_name)
        self.selection_badge = QLabel("AGUARDANDO SELEÇÃO")
        self.selection_badge.setObjectName("InspectorBadge")
        detail.addWidget(self.selection_badge, 0, Qt.AlignmentFlag.AlignLeft)
        self.selection_path = self._detail_field(detail, "Caminho", "—")
        self.selection_size = self._detail_field(detail, "Tamanho", "—")
        self.selection_modified = self._detail_field(detail, "Última alteração", "—")
        detail.addStretch(1)
        open_files = theme.make_button("Abrir arquivos do projeto", "tonal", "▤")
        open_files.clicked.connect(lambda: self.navigate_requested.emit("files"))
        detail.addWidget(open_files)
        edit_partition = theme.make_button("Ferramentas de partição", "outlined", "⚙")
        edit_partition.clicked.connect(lambda: self.navigate_requested.emit("partitions"))
        detail.addWidget(edit_partition)
        body.addWidget(self.inspector)
        root.addLayout(body, 1)

        self.footer = hint("input/ preserva o firmware original   ·   work/ guarda as alterações   ·   output/ recebe as imagens compiladas")
        root.addWidget(self.footer)

    def _workflow_step(self, title: str, subtitle: str, destination: str) -> QPushButton:
        button = QPushButton(f"{title}\n{subtitle}")
        button.setObjectName("WorkflowStep")
        button.setCursor(Qt.CursorShape.PointingHandCursor if destination else Qt.CursorShape.ArrowCursor)
        button.setMinimumHeight(48)
        if destination:
            button.clicked.connect(lambda _checked=False, key=destination: self.navigate_requested.emit(key))
        return button

    def _workflow_arrow(self) -> QLabel:
        arrow = QLabel("›")
        arrow.setObjectName("WorkflowArrow")
        arrow.setAlignment(Qt.AlignmentFlag.AlignCenter)
        return arrow

    def _status_chip(self, label: str, value: str) -> QFrame:
        frame = QFrame()
        frame.setObjectName("WorkbenchChip")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(10, 6, 10, 6)
        layout.setSpacing(1)
        cap = QLabel(label)
        cap.setObjectName("ChipCaption")
        val = QLabel(value)
        val.setObjectName("ChipValue")
        layout.addWidget(cap)
        layout.addWidget(val)
        frame.value_label = val
        return frame

    def _detail_field(self, layout: QVBoxLayout, caption: str, value: str) -> QLabel:
        label = QLabel(caption.upper())
        label.setObjectName("InspectorCaption")
        layout.addWidget(label)
        result = QLabel(value)
        result.setObjectName("InspectorValue")
        result.setWordWrap(True)
        result.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        layout.addWidget(result)
        return result

    def refresh(self, *_args) -> None:
        project = self.state.current_project
        try:
            ok, total = self.state.binary_counts()
        except Exception:
            ok, total = 0, 0
        pct = int(ok * 100 / total) if total else 0
        self.bin_gauge.set_value(pct, f"{ok}/{total}", f"{pct}% disponíveis")
        self._image_paths = []
        if project is not None:
            found: dict[str, Path] = {}
            for folder in (project.input_dir, project.work_dir, project.output_dir):
                try:
                    for path in folder.rglob("*.img"):
                        found.setdefault(str(path.resolve()).lower(), path)
                        if len(found) >= 300:
                            break
                except OSError:
                    continue
            self._image_paths = sorted(found.values(), key=lambda path: (path.name.lower(), str(path).lower()))
        self.table.setRowCount(0)
        total = 0
        for path in self._image_paths:
            try:
                size = path.stat().st_size
                modified = path.stat().st_mtime
            except OSError:
                size, modified = 0, 0
            total += size
            local = self._location_label(path, project)
            state = self._image_state(path, project)
            row = self.table.rowCount()
            self.table.insertRow(row)
            name = table_item(path.name, theme.ON_SURFACE)
            font = QFont(name.font())
            font.setBold(True)
            name.setFont(font)
            name.setData(Qt.ItemDataRole.UserRole, str(path))
            self.table.setItem(row, 0, name)
            self.table.setItem(row, 1, table_item(local, theme.MUTED))
            self.table.setItem(row, 2, table_item(human_size(size, 1), theme.MUTED))
            self.table.setItem(row, 3, table_item(state, theme.SUCCESS if state == "Extraído" else theme.MUTED))
        self.project_chip.value_label.setText(project.name if project else "Nenhum projeto")
        self.count_chip.value_label.setText(str(len(self._image_paths)))
        self.size_chip.value_label.setText(human_size(total, 1))
        self.title.setText(project.name if project else "Visão geral da ROM")
        self.subtitle.setText("Árvore de firmware e detalhes do item selecionado." if project else "Crie ou selecione um projeto para começar a trabalhar na ROM.")
        self.table.setPlaceholderText("Nenhuma imagem .img encontrada no projeto") if hasattr(self.table, "setPlaceholderText") else None
        if self.table.rowCount():
            self.table.selectRow(0)
        else:
            self._clear_selection()

    def _location_label(self, path: Path, project) -> str:
        try:
            relative = path.relative_to(project.dir)
            return relative.parts[0] if relative.parts else "projeto"
        except (ValueError, AttributeError):
            return "arquivo"

    def _image_state(self, path: Path, project) -> str:
        try:
            rel = path.relative_to(project.work_dir)
            if len(rel.parts) > 1 and (project.work_dir / "extracted" / path.stem).exists():
                return "Extraído"
        except (ValueError, AttributeError):
            pass
        return "Origem"

    def _filter_rows(self, value: str) -> None:
        query = value.strip().casefold()
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            path = item.data(Qt.ItemDataRole.UserRole) if item else ""
            self.table.setRowHidden(row, query not in str(path).casefold())

    def _show_selection(self) -> None:
        items = self.table.selectedItems()
        if not items:
            self._clear_selection()
            return
        path = Path(str(self.table.item(items[0].row(), 0).data(Qt.ItemDataRole.UserRole)))
        self.selection_name.setText(path.name)
        self.selection_badge.setText(self.table.item(items[0].row(), 3).text().upper())
        self.selection_path.setText(str(path))
        try:
            stat = path.stat()
            self.selection_size.setText(human_size(stat.st_size, 2))
            self.selection_modified.setText(__import__("datetime").datetime.fromtimestamp(stat.st_mtime).strftime("%d/%m/%Y %H:%M"))
        except OSError:
            self.selection_size.setText("Indisponível")
            self.selection_modified.setText("Indisponível")

    def _clear_selection(self) -> None:
        self.selection_name.setText("Nenhuma imagem selecionada")
        self.selection_badge.setText("AGUARDANDO SELEÇÃO")
        self.selection_path.setText("—")
        self.selection_size.setText("—")
        self.selection_modified.setText("—")
