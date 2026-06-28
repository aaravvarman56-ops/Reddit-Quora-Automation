"""
rate_limiter.py
===============

A tiny helper that pauses between actions and enforces a maximum number of
actions per run. This is the single most important tool for *not* getting your
account flagged: real humans don't post 100 times in 10 seconds.

How it works:
  - Before each action, call `limiter.wait()`.
  - It sleeps a RANDOM number of seconds (between the configured min and max),
    which looks more natural than a fixed delay.
  - It also counts actions and raises an error once you hit the safety cap.
"""

from __future__ import annotations

import random
import time

from src.config import RateLimitConfig
from src.logger import get_logger

log = get_logger(__name__)


class RateLimitExceeded(Exception):
    """Raised when the configured maximum number of actions per run is reached."""


class RateLimiter:
    def __init__(self, config: RateLimitConfig, sleep_func=time.sleep) -> None:
        # `sleep_func` is injectable so tests can run instantly without waiting.
        self._config = config
        self._sleep = sleep_func
        self._actions_done = 0

    def register_action(self) -> None:
        """Count one action and stop everything if we've hit the safety cap."""
        self._actions_done += 1
        if self._actions_done > self._config.max_actions_per_run:
            raise RateLimitExceeded(
                f"Reached the safety limit of {self._config.max_actions_per_run} "
                "actions per run. Stopping to protect your account. "
                "Increase 'max_actions_per_run' in config.yaml if this is intended."
            )

    def wait(self) -> None:
        """Pause for a random, human-like amount of time before the next action."""
        delay = random.uniform(
            self._config.min_delay_seconds, self._config.max_delay_seconds
        )
        log.info("Waiting %.1f seconds before the next action...", delay)
        self._sleep(delay)
