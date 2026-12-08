"""Cartões informativos e de ação rápida reutilizáveis nas views (M3 Expressive)."""
from __future__ import annotations

from typing import Callable

import flet as ft

from ui.theme import (
    BORDER,
    ERROR,
    MUTED,
    PRIMARY,
    RADIUS_CARD,
    SUCCESS,
    TEXT,
    m3_card,
    section_title,
    tonal_icon_box,
)


def metric_card(title: str, value: str, subtitle: str = "", color: str = PRIMARY) -> ft.Container:
    """Cartão com métrica destacada e ícone tonal."""
    content = ft.Column(
        [
            tonal_icon_box(ft.Icons.INSIGHTS, color=color, size=40, icon_size=20),
            ft.Text(str(value), size=26, weight=ft.FontWeight.BOLD, color=TEXT),
            section_title(title, size=13),
            ft.Text(subtitle, size=12, color=MUTED) if subtitle else ft.Container(height=0),
        ],
        spacing=6,
    )
    return m3_card(content, expand=True)


def tool_status_card(name: str, exists: bool, source: str = "", path: str = "") -> ft.Container:
    """Cartão com status de uma ferramenta do core."""
    color = SUCCESS if exists else ERROR
    return m3_card(
        ft.Column(
            [
                ft.Row(
                    [
                        tonal_icon_box(
                            ft.Icons.CHECK_CIRCLE if exists else ft.Icons.ERROR_OUTLINE,
                            color=color,
                            size=40,
                            icon_size=20,
                        ),
                        section_title(name, size=15, expand=True),
                    ],
                    spacing=10,
                ),
                ft.Text(f"{'OK' if exists else '—'} · {source or '-'}", size=12, color=color),
                ft.Text(path or "-", size=11, color=MUTED, selectable=True, max_lines=2),
            ],
            spacing=8,
        ),
        expand=True,
    )


def quick_action_card(title: str, subtitle: str, icon: object, on_click: Callable, color: str = PRIMARY) -> ft.Container:
    """Cartão clicável para uma ação rápida."""
    return m3_card(
        ft.TextButton(
            content=ft.Row(
                [
                    tonal_icon_box(icon, color=color, size=48, icon_size=24),
                    ft.Column(
                        [
                            section_title(title, size=16),
                            ft.Text(subtitle, size=12, color=MUTED),
                        ],
                        spacing=3,
                        expand=True,
                    ),
                ],
                spacing=12,
            ),
            on_click=on_click,
            expand=True,
        ),
        expand=True,
        radius=RADIUS_CARD,
    )


def partition_card(name: str, size: str = "-", fs: str = "-", path: str = "") -> ft.Container:
    """Cartão de partição detectada."""
    return m3_card(
        ft.Row(
            [
                tonal_icon_box(ft.Icons.STORAGE, color=PRIMARY, size=44, icon_size=22),
                ft.Column(
                    [
                        section_title(name, size=15),
                        ft.Text(f"{fs} · {size}", size=12, color=MUTED),
                        ft.Text(path, size=11, color=MUTED, selectable=True, max_lines=1)
                        if path
                        else ft.Container(height=0),
                    ],
                    spacing=3,
                    expand=True,
                ),
            ],
            spacing=10,
        ),
        border=ft.Border.all(1, BORDER),
        expand=True,
    )
