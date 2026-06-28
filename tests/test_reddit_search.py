"""
test_reddit_search.py
=====================

Tests the `reddit search` command, which SAVES posts and never replies.

We can't reach the real Reddit in tests (and shouldn't), so we replace
RedditBot.search with a fake that returns canned posts, then check that the
command writes them to a JSON file correctly.
"""

from __future__ import annotations

import json

import main
from src.reddit.reddit_bot import RedditBot

FAKE_POSTS = [
    {
        "id": "p1", "title": "Best flooring for a commercial office?",
        "body": "We're fitting out a new office.", "url": "https://reddit.com/r/x/p1",
        "subreddit": "InteriorDesign", "author": "alice", "score": 12,
        "num_comments": 3, "created_utc": 1.0,
    },
    {
        "id": "p2", "title": "Acoustic panels for open-plan layouts",
        "body": "", "url": "https://reddit.com/r/y/p2",
        "subreddit": "architecture", "author": "bob", "score": 5,
        "num_comments": 1, "created_utc": 2.0,
    },
]


def test_reddit_search_saves_posts_and_does_not_post(tmp_path, monkeypatch, capsys):
    # Replace the real (network) search with a fake one.
    monkeypatch.setattr(RedditBot, "search", lambda self, query, limit, sort: FAKE_POSTS)

    out_file = tmp_path / "results.json"
    exit_code = main.main([
        "reddit", "search",
        "--query", "Commercial Interior Design",
        "--limit", "20", "--sort", "new",
        "--out", str(out_file),
    ])

    assert exit_code == 0
    assert out_file.exists()

    saved = json.loads(out_file.read_text(encoding="utf-8"))
    assert saved["query"] == "Commercial Interior Design"
    assert saved["sort"] == "new"
    assert saved["count"] == 2
    assert saved["posts"][0]["title"].startswith("Best flooring")

    # The posts should be shown to the user...
    printed = capsys.readouterr().out
    assert "Best flooring" in printed
    # ...and nothing should have been posted (no "[DRY-RUN] Would comment").
    assert "Would comment" not in printed
