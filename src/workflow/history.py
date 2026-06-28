"""
history.py
==========

Keeps a permanent record of every post/question you have ALREADY answered
(published), so the bot never answers the same one twice. It's a single JSON
file at `data/history.json` holding a list of entries.

Each entry:

    {
      "platform": "reddit",
      "source_id": "abc123",
      "source_url": "https://reddit.com/...",
      "source_title": "Best flooring for an office?",
      "published_at": "2026-06-28T10:05:00",
      "result_url": "https://reddit.com/...comment..."
    }
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from src.config import PROJECT_ROOT
from src.logger import get_logger

log = get_logger(__name__)

HISTORY_FILE = PROJECT_ROOT / "data" / "history.json"


class History:
    """Loads and appends to the answered-posts history file."""

    def __init__(self, history_file: Path = HISTORY_FILE) -> None:
        self._file = history_file
        self._file.parent.mkdir(parents=True, exist_ok=True)

    def _load(self) -> list[dict]:
        if not self._file.exists():
            return []
        return json.loads(self._file.read_text(encoding="utf-8"))

    def _save(self, entries: list[dict]) -> None:
        self._file.write_text(json.dumps(entries, indent=2), encoding="utf-8")

    def is_answered(self, platform: str, source_id: str) -> bool:
        """True if we've already published an answer to this post/question."""
        return any(
            entry["platform"] == platform and entry["source_id"] == source_id
            for entry in self._load()
        )

    def add(
        self,
        platform: str,
        source_id: str,
        source_url: str,
        source_title: str,
        result_url: str = "",
    ) -> None:
        """Append a new answered-post record."""
        entries = self._load()
        entries.append(
            {
                "platform": platform,
                "source_id": source_id,
                "source_url": source_url,
                "source_title": source_title,
                "published_at": datetime.now().isoformat(timespec="seconds"),
                "result_url": result_url,
            }
        )
        self._save(entries)
        log.info("Recorded in history: %s post %s", platform, source_id)

    def all(self) -> list[dict]:
        """Return every history entry (newest last)."""
        return self._load()
