"""Cartões informativos e de ação rápida reutilizáveis nas views."""
from __future__ import annotations

from typing import Callable, Optional

import flet as ft

from ui.theme import ACCENT, BORDER, CARD_ALT, MUTED, SUCCESS, TEXT, ERROR, card, section_title


def metric_card(title: str, value: str, subtitle: str = "", color: str = ACCENT) -> ft.Container:
    """Cartão com métrica destacada."""
    content = ft.Column(
        [
            ft.Text(title, size=11, color=MUTED),
            ft.Text(str(value), size=22, weight=ft.FontWeight.BOLD, color=color),
            ft.Text(subtitle, size=11, color=MUTED) if subtitle else ft.Container(height=0),
        ],
        spacing=2,
    )
    return card(content, expand=True, bgcolor=CARD_ALT)


def tool_status_card(name: str, exists: bool, source: str = "", path: str = "") -> ft.Container:
    """Cartão com status de uma ferramenta do core."""
    color = SUCCESS if exists else ERROR
    return card(
        ft.Column(
            [
                ft.Row([ft.Icon(ft.Icons.CHECK_CIRCLE if exists else ft.Icons.ERROR_OUTLINE, color=color, size=16), ft.Text(name, weight=ft.FontWeight.BOLD, size=13)]),
                ft.Text(f"{'OK' if exists else '—'} · {source or '-'}", size=11, color=color),
                ft.Text(path or "-", size=10, color=MUTED, selectable=True, max_lines=2),
            ],
            spacing=4,
        ),
        bgcolor=CARD_ALT,
        expand=True,
    )


def quick_action_card(title: str, subtitle: str, icon: object, on_click: Callable, color: str = ACCENT) -> ft.Container:
    """Cartão clicável para uma ação rápida."""
    return card(
        ft.TextButton(
            content=ft.Row(
                [
                    ft.Icon(icon, color=color, size=24),
                    ft.Column(
                        [ft.Text(title, weight=ft.FontWeight.BOLD, color=TEXT), ft.Text(subtitle, size=11, color=MUTED)],
                        spacing=2,
                        expand=True,
                    ),
                ],
                spacing=10,
            ),
            on_click=on_click,
        ),
        bgcolor=CARD_ALT,
        expand=True,
    )


def partition_card(name: str, size: str = "-", fs: str = "-", path: str = "") -> ft.Container:
    """Cartão de partição detectada."""
    return card(
        ft.Row(
            [
                ft.Icon(ft.Icons.STORAGE, color=ACCENT, size=18),
                ft.Column(
                    [
                        ft.Text(name, weight=ft.FontWeight.BOLD, size=13),
                        ft.Text(f"{fs} · {size}", size=11, color=MUTED),
                        ft.Text(path, size=10, color=MUTED, selectable=True, max_lines=1) if path else ft.Container(height=0),
                    ],
                    spacing=2,
                    expand=True,
                ),
            ],
            spacing=8,
        ),
        bgcolor=CARD_ALT,
        border=ft.Border.all(1, BORDER),
        expand=True,
    )
