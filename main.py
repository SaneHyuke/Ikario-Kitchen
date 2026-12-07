from __future__ import annotations

import flet as ft

from ui.app import main


if __name__ == "__main__":
    # Flet 1.x uses ft.run(); older versions use ft.app(target=...)
    if hasattr(ft, "run"):
        ft.run(main)
    else:
        ft.app(target=main)
