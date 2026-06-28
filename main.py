#!/usr/bin/env python3
"""
main.py
=======

This is the program you actually run. It reads commands from the terminal and
calls the right bot. Try `python main.py --help` to see everything available.

Examples:
    python main.py reddit post --subreddit test --title "Hi" --body "Hello"
    python main.py reddit comment --post-id abc123 --text "Nice!"
    python main.py reddit monitor --subreddit learnpython --keyword beginner
    python main.py quora answer --url "https://www.quora.com/..." --text "My answer"
    python main.py run-batch --file data/posts.example.json

The structure below uses Python's built-in `argparse` to create a friendly
command-line interface with subcommands.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from src.config import Config, ConfigError, load_config
from src.logger import get_logger, setup_logging
from src.rate_limiter import RateLimitExceeded, RateLimiter


def build_parser() -> argparse.ArgumentParser:
    """Define all commands and their options."""
    parser = argparse.ArgumentParser(
        prog="main.py",
        description="Automate Reddit (official API) and Quora (browser).",
    )
    subparsers = parser.add_subparsers(dest="platform", required=True)

    # ---- reddit ----
    reddit = subparsers.add_parser("reddit", help="Reddit actions")
    reddit_actions = reddit.add_subparsers(dest="action", required=True)

    r_post = reddit_actions.add_parser("post", help="Submit a text post")
    r_post.add_argument("--subreddit", required=True, help="Subreddit name (no 'r/')")
    r_post.add_argument("--title", required=True)
    r_post.add_argument("--body", default="")

    r_comment = reddit_actions.add_parser("comment", help="Comment on a post")
    r_comment.add_argument("--post-id", required=True, help="The post's ID, e.g. abc123")
    r_comment.add_argument("--text", required=True)

    r_monitor = reddit_actions.add_parser("monitor", help="Watch a subreddit for a keyword")
    r_monitor.add_argument("--subreddit", required=True)
    r_monitor.add_argument("--keyword", required=True)

    # ---- quora ----
    quora = subparsers.add_parser("quora", help="Quora actions")
    quora_actions = quora.add_subparsers(dest="action", required=True)

    q_answer = quora_actions.add_parser("answer", help="Answer a question")
    q_answer.add_argument("--url", required=True, help="Full URL of the Quora question")
    q_answer.add_argument("--text", required=True)

    # ---- run-batch ----
    batch = subparsers.add_parser("run-batch", help="Run many actions from a JSON file")
    batch.add_argument("--file", required=True, help="Path to a JSON file of actions")

    return parser


def _do_reddit(args, config: Config, limiter: RateLimiter) -> None:
    """Dispatch a Reddit subcommand."""
    from src.reddit.reddit_bot import RedditBot

    bot = RedditBot(config, limiter)
    if args.action == "post":
        bot.submit_post(args.subreddit, args.title, args.body)
    elif args.action == "comment":
        bot.add_comment(args.post_id, args.text)
    elif args.action == "monitor":
        bot.monitor(args.subreddit, args.keyword)


def _do_quora(args, config: Config, limiter: RateLimiter) -> None:
    """Dispatch a Quora subcommand."""
    from src.quora.quora_bot import QuoraBot

    bot = QuoraBot(config, limiter)
    if args.action == "answer":
        bot.answer_question(args.url, args.text)


def _run_batch(file_path: str, config: Config, limiter: RateLimiter) -> None:
    """
    Read a JSON file describing a list of actions and run each one.

    See data/posts.example.json for the expected format.
    """
    log = get_logger(__name__)
    path = Path(file_path)
    if not path.exists():
        log.error("Batch file not found: %s", file_path)
        return

    actions = json.loads(path.read_text(encoding="utf-8"))
    log.info("Loaded %d action(s) from %s", len(actions), file_path)

    from src.quora.quora_bot import QuoraBot
    from src.reddit.reddit_bot import RedditBot

    reddit_bot = RedditBot(config, limiter)
    quora_bot = QuoraBot(config, limiter)

    for index, item in enumerate(actions, start=1):
        platform = item.get("platform")
        action = item.get("action")
        log.info("Batch item %d/%d: %s %s", index, len(actions), platform, action)
        try:
            if platform == "reddit" and action == "post":
                reddit_bot.submit_post(item["subreddit"], item["title"], item.get("body", ""))
            elif platform == "reddit" and action == "comment":
                reddit_bot.add_comment(item["post_id"], item["text"])
            elif platform == "quora" and action == "answer":
                quora_bot.answer_question(item["url"], item["text"])
            else:
                log.warning("Skipping unknown action: %s %s", platform, action)
        except RateLimitExceeded as error:
            log.warning("Stopping batch early: %s", error)
            break


def main(argv: list[str] | None = None) -> int:
    """Program entry point. Returns an exit code (0 = success)."""
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        config = load_config()
    except ConfigError as error:
        print(f"Configuration error: {error}", file=sys.stderr)
        return 1

    setup_logging(config.log_level)
    log = get_logger(__name__)

    if config.dry_run:
        log.info("DRY-RUN is ON. Nothing will actually be posted. "
                 "Set dry_run: false in config.yaml when you're ready.")

    limiter = RateLimiter(config.rate_limit)

    try:
        if args.platform == "reddit":
            _do_reddit(args, config, limiter)
        elif args.platform == "quora":
            _do_quora(args, config, limiter)
        elif args.platform == "run-batch":
            _run_batch(args.file, config, limiter)
    except ConfigError as error:
        log.error("%s", error)
        return 1
    except RateLimitExceeded as error:
        log.warning("%s", error)
        return 0
    except KeyboardInterrupt:
        log.info("Stopped by user (Ctrl+C).")
        return 0

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
