"""
test_workflow.py
================

Tests for the research/draft/approve workflow. These run WITHOUT any Reddit,
Quora, or AI account — they use a temporary folder and the no-API-key fallback.
"""

from __future__ import annotations

from src.ai.answer_generator import AnswerGenerator
from src.config import Config
from src.workflow.drafts import STATUS_APPROVED, STATUS_PENDING, Draft, DraftStore
from src.workflow.history import History


def _make_draft(draft_id: str = "reddit-abc123") -> Draft:
    return Draft(
        id=draft_id,
        platform="reddit",
        source_id="abc123",
        source_url="https://reddit.com/r/test/abc123",
        source_title="Best flooring for an office?",
        question="Best flooring for an office?",
        answer="Consider luxury vinyl tile for durability.",
    )


def test_draft_save_and_load(tmp_path):
    """A saved draft can be read back with all fields intact."""
    store = DraftStore(drafts_dir=tmp_path)
    store.save(_make_draft())

    loaded = store.get("reddit-abc123")
    assert loaded is not None
    assert loaded.platform == "reddit"
    assert loaded.status == STATUS_PENDING
    assert "vinyl" in loaded.answer


def test_draft_approve_changes_status(tmp_path):
    """Approving a draft updates its status and stamps approved_at."""
    store = DraftStore(drafts_dir=tmp_path)
    store.save(_make_draft())

    updated = store.set_status("reddit-abc123", STATUS_APPROVED)
    assert updated is not None
    assert updated.status == STATUS_APPROVED
    assert updated.approved_at is not None


def test_exists_for_source_prevents_duplicates(tmp_path):
    """We can detect when a source already has a draft."""
    store = DraftStore(drafts_dir=tmp_path)
    assert store.exists_for_source("reddit", "abc123") is False
    store.save(_make_draft())
    assert store.exists_for_source("reddit", "abc123") is True


def test_history_records_and_detects(tmp_path):
    """History records an answered post and reports it as answered."""
    history = History(history_file=tmp_path / "history.json")
    assert history.is_answered("reddit", "abc123") is False
    history.add("reddit", "abc123", "https://reddit.com/x", "A title")
    assert history.is_answered("reddit", "abc123") is True


def test_answer_generator_template_fallback_without_key():
    """With no API key, the generator returns a clearly-labelled template."""
    config = Config(anthropic_api_key="")  # no key
    answer = AnswerGenerator(config).generate("Best flooring for an office?")
    assert "DRAFT TEMPLATE" in answer
    assert "Best flooring for an office?" in answer
