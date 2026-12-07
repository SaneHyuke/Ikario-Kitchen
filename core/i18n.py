from __future__ import annotations

import json
from pathlib import Path
from typing import Dict

from .config import LOCALES_DIR


class I18n:
    def __init__(self, locale: str = "pt_BR"):
        self.locale = locale
        self.messages: Dict[str, str] = {}
        self.load(locale)

    def available_locales(self):
        if not LOCALES_DIR.exists():
            return ["pt_BR", "en_US"]
        items = sorted([p.stem for p in LOCALES_DIR.glob("*.json")])
        return items or ["pt_BR", "en_US"]

    def load(self, locale: str) -> None:
        self.locale = locale
        path = LOCALES_DIR / f"{locale}.json"
        if not path.exists():
            # Fallback to en_US then empty.
            path = LOCALES_DIR / "en_US.json"
        if path.exists():
            self.messages = json.loads(path.read_text(encoding="utf-8"))
        else:
            self.messages = {}

    def t(self, key: str, **kwargs) -> str:
        text = self.messages.get(key, key)
        try:
            return text.format(**kwargs)
        except Exception:
            return text
