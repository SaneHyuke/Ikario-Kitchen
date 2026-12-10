"""Project home: a calm, action-first starting point for UKA Kitchen."""
from __future__ import annotations

from pathlib import Path
from typing import Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from .. import theme
from ..widgets import Card, MetricCard, SectionHeader, hint, human_size
from .base_view import BaseView


class DashboardView(BaseView):
    """Welcome panel with project status and shortcuts into existing workflows."""

    view_key = "dashboard"
    navigate_requested = Signal(str)
    new_project_requested = Signal()

    def __init__(self, state, parent: Optional[QWidget] = None):
        super().__init__(state, parent)
        self._build()
        self.state.projects_changed.connect(self.refresh)
        self.state.project_changed.connect(self.refresh)
        self.state.progress_changed.connect(self._on_progress)
        self.refresh()

    def _build(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(26, 22, 26, 20)
        root.setSpacing(16)

        hero = QFrame()
        hero.setObjectName("WelcomeHero")
        hero_layout = QHBoxLayout(hero)
        hero_layout.setContentsMargins(22, 20, 22, 20)
        hero_layout.setSpacing(20)

        intro = QVBoxLayout()
        intro.setSpacing(5)
        eyebrow = QLabel("UKA KITCHEN  /  ROM WORKSPACE")
        eyebrow.setObjectName("HeroEyebrow")
        intro.addWidget(eyebrow)
        self.title = QLabel("Sua próxima ROM começa aqui")
        self.title.setObjectName("HeroTitle")
        self.title.setWordWrap(True)
        intro.addWidget(self.title)
        self.subtitle = QLabel("Organize os arquivos, edite partições e prepare um pacote pronto para flash.")
        self.subtitle.setObjectName("HeroSubtitle")
        self.subtitle.setWordWrap(True)
        intro.addWidget(self.subtitle)
        hero_layout.addLayout(intro, 1)

        hero_actions = QVBoxLayout()
        hero_actions.setSpacing(8)
        self.primary_action = theme.make_button("Selecionar firmware", "filled", "⇧")
        self.primary_action.setMinimumHeight(38)
        self.primary_action.clicked.connect(lambda: self.navigate_requested.emit("extract"))
        hero_actions.addWidget(self.primary_action)
        self.new_action = theme.make_button("Novo projeto", "outlined", "+")
        self.new_action.setMinimumHeight(34)
        self.new_action.clicked.connect(self.new_project_requested.emit)
        hero_actions.addWidget(self.new_action)
        hero_layout.addLayout(hero_actions)
        root.addWidget(hero)

        summary = QHBoxLayout()
        summary.setSpacing(12)
        self.project_metric = MetricCard("Projeto ativo", "Nenhum", "◈", theme.PRIMARY, "Crie ou selecione um projeto")
        self.files_metric = MetricCard("Imagens encontradas", "0", "▦", "#7FB4FF", "Na pasta de entrada, trabalho e saída")
        self.output_metric = MetricCard("Pasta de saída", "—", "↗", "#C7A0FF", "O pacote compilado será salvo aqui")
        for card in (self.project_metric, self.files_metric, self.output_metric):
            card.setMinimumHeight(100)
            summary.addWidget(card, 1)
        root.addLayout(summary)

        section = SectionHeader("Acesso rápido", "Continue o fluxo da sua ROM por uma destas áreas.", "✦", big=True)
        root.addWidget(section)

        actions = QHBoxLayout()
        actions.setSpacing(12)
        self._action_card(actions, "01", "Extrair firmware", "Importe ZIP, payload.bin, super.img ou imagens.", "⇩", "extract", theme.PRIMARY)
        self._action_card(actions, "02", "Editar partições", "Extraia, inspecione e reempacote imagens.", "▦", "partitions", "#7FB4FF")
        self._action_card(actions, "03", "Boot e kernel", "Descompacte imagens e ajuste opções de boot.", "◈", "boot", "#FFC46B")
        self._action_card(actions, "04", "Debloater", "Revise aplicativos e personalizações do sistema.", "✂", "debloater", "#C7A0FF")
        root.addLayout(actions)

        footer = QHBoxLayout()
        self.project_path_label = hint("Selecione um projeto para ver os detalhes.")
        self.project_path_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        footer.addWidget(self.project_path_label, 1)
        self.binary_label = QLabel("")
        self.binary_label.setObjectName("HomeStatus")
        footer.addWidget(self.binary_label)
        root.addLayout(footer)
        root.addStretch(1)

    def _action_card(self, layout: QHBoxLayout, number: str, title: str, description: str, glyph: str, destination: str, color: str) -> None:
        card = Card(padding=14, role="ActionCard")
        card.setCursor(Qt.CursorShape.PointingHandCursor)
        card.setMinimumHeight(140)
        top = QHBoxLayout()
        icon = QLabel(glyph)
        icon.setObjectName("ActionGlyph")
        icon.setProperty("accent", color)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setFixedSize(36, 36)
        top.addWidget(icon)
        top.addStretch(1)
        index = QLabel(number)
        index.setObjectName("ActionNumber")
        top.addWidget(index)
        card.add_layout(top)
        name = QLabel(title)
        name.setObjectName("ActionTitle")
        card.add(name)
        detail = QLabel(description)
        detail.setObjectName("ActionDescription")
        detail.setWordWrap(True)
        card.add(detail, 1)
        open_label = QLabel("Abrir área  ↗")
        open_label.setObjectName("ActionOpen")
        card.add(open_label)
        card.mousePressEvent = lambda event, key=destination: self.navigate_requested.emit(key)  # type: ignore[method-assign]
        layout.addWidget(card, 1)

    def refresh(self, *_args) -> None:
        project = self.state.current_project
        images: dict[str, Path] = {}
        if project is not None:
            for folder in (project.input_dir, project.work_dir, project.output_dir):
                try:
                    for image in folder.rglob("*.img"):
                        images.setdefault(image.name.lower(), image)
                        if len(images) >= 128:
                            break
                except (OSError, AttributeError):
                    continue
        if project is None:
            self.project_metric.set_value("Nenhum", "Crie ou selecione um projeto")
            self.files_metric.set_value("0", "Nenhuma imagem carregada")
            self.output_metric.set_value("—", "Aguardando projeto")
            self.project_path_label.setText("Crie um projeto ou selecione um existente no topo para começar.")
            self.title.setText("Sua próxima ROM começa aqui")
            self.subtitle.setText("Organize os arquivos, edite partições e prepare um pacote pronto para flash.")
            self.primary_action.setText("Selecionar firmware")
        else:
            total = 0
            for image in images.values():
                try:
                    total += image.stat().st_size
                except OSError:
                    pass
            self.project_metric.set_value(project.name, "Projeto pronto para continuar")
            self.files_metric.set_value(str(len(images)), f"{human_size(total, 1)} em imagens detectadas")
            self.output_metric.set_value("output/", "Pasta do projeto")
            self.project_path_label.setText(f"Projeto: {project.dir}")
            self.title.setText(f"Olá, {project.name}")
            self.subtitle.setText("Seu espaço de trabalho está pronto. Escolha uma etapa para continuar a edição da ROM.")
            self.primary_action.setText("Continuar extração")
        try:
            ok, count = self.state.binary_counts()
            self.binary_label.setText(f"Ferramentas: {ok}/{count} disponíveis")
            theme.pill_style(self.binary_label, theme.SUCCESS if count and ok == count else theme.WARNING)
        except Exception:
            self.binary_label.setText("Ferramentas externas")

    def _on_progress(self, _value: float) -> None:
        # Keep the home view responsive to operation progress via the shared status area.
        pass
