"""
logger.py
=========

Sets up logging so that messages appear BOTH on your screen and in a file at
`logs/app.log`. Using logging (instead of plain `print`) means every action is
timestamped and saved, which is invaluable when something goes wrong.

Usage from anywhere in the project:

    from src.logger import get_logger
    log = get_logger(__name__)
    log.info("Something happened")
"""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOG_DIR = PROJECT_ROOT / "logs"
LOG_FILE = LOG_DIR / "app.log"

# Tracks whether we've already configured logging, so we only do it once.
_CONFIGURED = False


def setup_logging(level: str = "INFO") -> None:
    """
    Configure the root logger. Call this once, early, in main.py.

    `level` is one of: DEBUG, INFO, WARNING, ERROR.
    """
    global _CONFIGURED
    if _CONFIGURED:
        return

    LOG_DIR.mkdir(parents=True, exist_ok=True)

    numeric_level = getattr(logging, level.upper(), logging.INFO)

    # A clear format: time, level, which module, and the message.
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # 1. Print to the screen (console).
    console = logging.StreamHandler()
    console.setFormatter(formatter)

    # 2. Save to a rotating file (keeps the last ~1 MB across 3 files).
    file_handler = RotatingFileHandler(
        LOG_FILE, maxBytes=1_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setFormatter(formatter)

    root = logging.getLogger()
    root.setLevel(numeric_level)
    root.handlers.clear()  # avoid duplicate logs if called twice
    root.addHandler(console)
    root.addHandler(file_handler)

    _CONFIGURED = True


def get_logger(name: str) -> logging.Logger:
    """Return a named logger. Names usually come from `__name__`."""
    return logging.getLogger(name)
