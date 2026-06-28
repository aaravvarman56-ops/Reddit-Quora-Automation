"""
drafts.py
=========

A "draft" is one proposed answer that the bot generated but has NOT posted.
Each draft is saved as its own small JSON file inside the `drafts/` folder, so
you can:

  - open it in any text editor,
  - read the question and the suggested answer,
  - EDIT the answer text yourself before approving,
  - then approve or reject it.

Nothing is ever posted from here. Posting only happens later, and only for
drafts you have explicitly approved (see `python main.py publish`).

A draft's `status` moves through these stages:

    pending  ->  approved  ->  published
        \\-----> rejected

Each draft file looks like this:

    {
      "id": "reddit-abc123",
      "platform": "reddit",
      "status": "pending",
      "source_id": "abc123",
      "source_url": "https://reddit.com/...",
      "source_title": "Best flooring for an office?",
      "question": "Full text of the post/question we are answering",
      "answer": "The helpful answer the AI drafted (edit me!)",
      "created_at": "2026-06-28T10:00:00",
      "approved_at": null,
      "published_at": null
    }
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from src.config import PROJECT_ROOT
from src.logger import get_logger

log = get_logger(__name__)

DRAFTS_DIR = PROJECT_ROOT / "drafts"

# The allowed status values, kept in one place to avoid typos.
STATUS_PENDING = "pending"
STATUS_APPROVED = "approved"
STATUS_REJECTED = "rejected"
STATUS_PUBLISHED = "published"


@dataclass
class Draft:
    """One proposed answer awaiting your review."""

    id: str
    platform: str          # "reddit" or "quora"
    source_id: str         # the post/question ID (used to avoid duplicates)
    source_url: str
    source_title: str
    question: str
    answer: str
    status: str = STATUS_PENDING
    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    approved_at: str | None = None
    published_at: str | None = None


class DraftStore:
    """Reads and writes draft files in the `drafts/` folder."""

    def __init__(self, drafts_dir: Path = DRAFTS_DIR) -> None:
        self._dir = drafts_dir
        self._dir.mkdir(parents=True, exist_ok=True)

    def _path(self, draft_id: str) -> Path:
        # Replace characters that aren't safe in filenames.
        safe = draft_id.replace("/", "_")
        return self._dir / f"{safe}.json"

    def save(self, draft: Draft) -> Path:
        """Write a draft to disk and return its file path."""
        path = self._path(draft.id)
        path.write_text(json.dumps(asdict(draft), indent=2), encoding="utf-8")
        log.info("Saved draft '%s' -> %s", draft.id, path.name)
        return path

    def get(self, draft_id: str) -> Draft | None:
        """Load a single draft by its ID, or None if it doesn't exist."""
        path = self._path(draft_id)
        if not path.exists():
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
        return Draft(**data)

    def list_drafts(self, status: str | None = None) -> list[Draft]:
        """Return all drafts, optionally filtered to a single status."""
        drafts: list[Draft] = []
        for path in sorted(self._dir.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            draft = Draft(**data)
            if status is None or draft.status == status:
                drafts.append(draft)
        return drafts

    def exists_for_source(self, platform: str, source_id: str) -> bool:
        """True if we already have a draft for this exact post/question."""
        draft_id = f"{platform}-{source_id}"
        return self._path(draft_id).exists()

    def set_status(self, draft_id: str, status: str) -> Draft | None:
        """Change a draft's status and stamp the time. Returns the updated draft."""
        draft = self.get(draft_id)
        if draft is None:
            log.error("No draft found with id '%s'", draft_id)
            return None

        draft.status = status
        now = datetime.now().isoformat(timespec="seconds")
        if status == STATUS_APPROVED:
            draft.approved_at = now
        elif status == STATUS_PUBLISHED:
            draft.published_at = now

        self.save(draft)
        return draft
