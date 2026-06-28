"""
config.py
=========

Loads and validates all settings for the project from two sources:

  1. `.env`         -> secrets (passwords, API keys)         via python-dotenv
  2. `config.yaml`  -> behavior settings (delays, dry_run)   via PyYAML

Everything is bundled into a single `Config` object so the rest of the code can
simply do `config.reddit_client_id` or `config.dry_run` without worrying about
where the value came from.

If something required is missing, we raise a clear, beginner-friendly error
instead of crashing later with a confusing message.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv

# The project's top-level folder (one level up from this file's `src/` folder).
PROJECT_ROOT = Path(__file__).resolve().parent.parent


class ConfigError(Exception):
    """Raised when configuration is missing or invalid, with a helpful message."""


@dataclass
class RateLimitConfig:
    """Settings that control how fast the bot acts (to avoid bans)."""

    min_delay_seconds: float = 8.0
    max_delay_seconds: float = 20.0
    max_actions_per_run: int = 10


@dataclass
class Config:
    """All settings for the whole project, in one place."""

    # Behavior (from config.yaml)
    dry_run: bool = True
    log_level: str = "INFO"
    rate_limit: RateLimitConfig = field(default_factory=RateLimitConfig)

    # The subject you want to find and answer questions about.
    topic: str = "Commercial Interior Design"

    # How many results to gather per platform when researching.
    search_limit: int = 5

    # Reddit behavior
    reddit_monitor_limit: int = 25
    reddit_auto_reply_text: str = ""

    # Quora behavior
    quora_headless: bool = False
    quora_timeout_ms: int = 30000

    # AI (answer drafting) behavior
    ai_model: str = "claude-opus-4-8"
    ai_effort: str = "medium"  # low | medium | high

    # Secrets (from .env) -- may be empty if the user only uses one platform.
    reddit_client_id: str = ""
    reddit_client_secret: str = ""
    reddit_username: str = ""
    reddit_password: str = ""
    reddit_user_agent: str = "reddit-quora-automation"
    quora_email: str = ""
    quora_password: str = ""
    anthropic_api_key: str = ""

    # ------------------------------------------------------------------ #
    # Validation helpers
    # ------------------------------------------------------------------ #
    def require_reddit(self) -> None:
        """Make sure all Reddit secrets are present; otherwise explain what's missing."""
        missing = [
            name
            for name, value in {
                "REDDIT_CLIENT_ID": self.reddit_client_id,
                "REDDIT_CLIENT_SECRET": self.reddit_client_secret,
                "REDDIT_USERNAME": self.reddit_username,
                "REDDIT_PASSWORD": self.reddit_password,
            }.items()
            if not value
        ]
        if missing:
            raise ConfigError(
                "Cannot use Reddit features because these values are missing "
                f"from your .env file: {', '.join(missing)}.\n"
                "See the README section 'Getting your Reddit API keys'."
            )

    def require_quora(self) -> None:
        """Make sure all Quora secrets are present; otherwise explain what's missing."""
        missing = [
            name
            for name, value in {
                "QUORA_EMAIL": self.quora_email,
                "QUORA_PASSWORD": self.quora_password,
            }.items()
            if not value
        ]
        if missing:
            raise ConfigError(
                "Cannot use Quora features because these values are missing "
                f"from your .env file: {', '.join(missing)}."
            )


def _load_yaml(config_path: Path) -> dict[str, Any]:
    """Read config.yaml into a dictionary. Returns {} if the file is absent."""
    if not config_path.exists():
        # Fall back to the example file so the project still runs out-of-the-box.
        example = config_path.parent / "config.example.yaml"
        if example.exists():
            config_path = example
        else:
            return {}
    with open(config_path, "r", encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    if not isinstance(data, dict):
        raise ConfigError(f"{config_path} must contain a YAML mapping (key: value pairs).")
    return data


def load_config(
    env_path: Path | None = None,
    config_path: Path | None = None,
) -> Config:
    """
    Build a `Config` object from .env and config.yaml.

    Parameters are optional and mainly exist so tests can point at example files.
    Normal users just call `load_config()` with no arguments.
    """
    env_path = env_path or (PROJECT_ROOT / ".env")
    config_path = config_path or (PROJECT_ROOT / "config.yaml")

    # 1. Load secrets from .env into environment variables.
    if env_path.exists():
        load_dotenv(env_path)
    else:
        # Try the example so first-time users aren't blocked, but warn via env.
        example_env = PROJECT_ROOT / ".env.example"
        if example_env.exists():
            load_dotenv(example_env)

    # 2. Load behavior settings from YAML.
    raw = _load_yaml(config_path)
    rate_raw = raw.get("rate_limit", {}) or {}
    reddit_raw = raw.get("reddit", {}) or {}
    quora_raw = raw.get("quora", {}) or {}
    ai_raw = raw.get("ai", {}) or {}

    return Config(
        dry_run=bool(raw.get("dry_run", True)),
        log_level=str(raw.get("log_level", "INFO")).upper(),
        rate_limit=RateLimitConfig(
            min_delay_seconds=float(rate_raw.get("min_delay_seconds", 8.0)),
            max_delay_seconds=float(rate_raw.get("max_delay_seconds", 20.0)),
            max_actions_per_run=int(rate_raw.get("max_actions_per_run", 10)),
        ),
        topic=str(raw.get("topic", "Commercial Interior Design")),
        search_limit=int(raw.get("search_limit", 5)),
        reddit_monitor_limit=int(reddit_raw.get("monitor_limit", 25)),
        reddit_auto_reply_text=str(reddit_raw.get("auto_reply_text", "")),
        quora_headless=bool(quora_raw.get("headless", False)),
        quora_timeout_ms=int(quora_raw.get("timeout_ms", 30000)),
        ai_model=str(ai_raw.get("model", "claude-opus-4-8")),
        ai_effort=str(ai_raw.get("effort", "medium")),
        # Secrets (os.getenv returns None if unset, so default to empty string).
        reddit_client_id=os.getenv("REDDIT_CLIENT_ID", ""),
        reddit_client_secret=os.getenv("REDDIT_CLIENT_SECRET", ""),
        reddit_username=os.getenv("REDDIT_USERNAME", ""),
        reddit_password=os.getenv("REDDIT_PASSWORD", ""),
        reddit_user_agent=os.getenv("REDDIT_USER_AGENT", "reddit-quora-automation"),
        quora_email=os.getenv("QUORA_EMAIL", ""),
        quora_password=os.getenv("QUORA_PASSWORD", ""),
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY", ""),
    )
