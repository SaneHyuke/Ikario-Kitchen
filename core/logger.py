from __future__ import annotations

import logging
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Callable, Deque, Optional

LogListener = Callable[[str], None]


class UILogHandler(logging.Handler):
    """Logging handler that forwards formatted lines to the UI."""

    def __init__(self, listener: Optional[LogListener] = None, max_lines: int = 2000):
        super().__init__()
        self.listener = listener
        self.buffer: Deque[str] = deque(maxlen=max_lines)

    def emit(self, record: logging.LogRecord) -> None:
        line = self.format(record)
        self.buffer.append(line)
        if self.listener:
            try:
                self.listener(line)
            except Exception:
                pass


def setup_logger(name: str = "ikario", log_file: Optional[Path] = None, listener: Optional[LogListener] = None) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(logging.DEBUG)
    logger.propagate = False

    # Avoid duplicate handlers when re-initializing.
    if logger.handlers:
        for h in list(logger.handlers):
            if isinstance(h, UILogHandler):
                h.listener = listener
        return logger

    fmt = logging.Formatter("%(asctime)s | %(levelname)-7s | %(message)s", "%H:%M:%S")

    stream = logging.StreamHandler()
    stream.setLevel(logging.INFO)
    stream.setFormatter(fmt)
    logger.addHandler(stream)

    ui_handler = UILogHandler(listener=listener)
    ui_handler.setLevel(logging.DEBUG)
    ui_handler.setFormatter(fmt)
    logger.addHandler(ui_handler)

    if log_file:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        fh = logging.FileHandler(log_file, encoding="utf-8")
        fh.setLevel(logging.DEBUG)
        fh.setFormatter(fmt)
        logger.addHandler(fh)

    return logger


def get_logger(name: str = "ikario") -> logging.Logger:
    return logging.getLogger(name)


def timestamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")
