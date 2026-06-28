"""
test_config.py
==============

A few small automated tests. They prove that the core pieces work WITHOUT
needing real Reddit/Quora accounts or the internet.

Run them with:

    pytest

These tests focus on:
  - Config loading (with sensible defaults).
  - The rate limiter's safety cap and "no real waiting" injection.
  - Dry-run behavior so we never accidentally post during tests.
"""

from __future__ import annotations

import pytest

from src.config import Config, ConfigError, RateLimitConfig, load_config
from src.rate_limiter import RateLimitExceeded, RateLimiter


def test_load_config_has_safe_defaults():
    """With no .env/config.yaml, dry_run must default to True (safe)."""
    config = load_config()
    assert isinstance(config.dry_run, bool)
    # The shipped example config keeps dry_run on.
    assert config.dry_run is True


def test_require_reddit_raises_when_missing():
    """Asking for Reddit features without keys gives a clear error."""
    config = Config()  # empty secrets
    with pytest.raises(ConfigError):
        config.require_reddit()


def test_rate_limiter_enforces_cap():
    """The limiter stops after max_actions_per_run actions."""
    config = RateLimitConfig(max_actions_per_run=2)
    # Inject a fake sleep so the test runs instantly.
    limiter = RateLimiter(config, sleep_func=lambda _seconds: None)
    limiter.register_action()
    limiter.register_action()
    with pytest.raises(RateLimitExceeded):
        limiter.register_action()


def test_dry_run_post_does_not_call_reddit(monkeypatch):
    """In dry-run, submit_post returns None and never touches the network."""
    from src.reddit.reddit_bot import RedditBot

    config = Config(dry_run=True)
    limiter = RateLimiter(config.rate_limit, sleep_func=lambda _s: None)
    bot = RedditBot(config, limiter)

    # If the bot tried to connect, this would raise — proving it didn't.
    monkeypatch.setattr(
        bot, "_client", lambda: (_ for _ in ()).throw(AssertionError("should not connect"))
    )

    result = bot.submit_post("test", "title", "body")
    assert result is None
