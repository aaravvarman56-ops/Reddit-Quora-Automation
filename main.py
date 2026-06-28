#!/usr/bin/env python3
"""
main.py
=======

This is the program you run. It reads commands from the terminal and runs them.
Try `python main.py --help` to see everything available.

The main workflow (research -> review -> approve -> publish):

    # 1. Find posts/questions about your topic and DRAFT answers (never posts):
    python main.py research --query "commercial interior design" --platform both

    # 2. See what was drafted:
    python main.py drafts list

    # 3. Read one draft in full (and edit the file by hand if you like):
    python main.py drafts show --id reddit-abc123

    # 4. Approve the ones you like (or reject ones you don't):
    python main.py drafts approve --id reddit-abc123
    python main.py drafts reject  --id reddit-def456

    # 5. Publish your APPROVED drafts (only posts when dry_run is false):
    python main.py publish

There are also lower-level commands (reddit/quora/run-batch) for direct actions.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from src.config import PROJECT_ROOT, Config, ConfigError, load_config
from src.logger import get_logger, setup_logging
from src.rate_limiter import RateLimitExceeded, RateLimiter
from src.workflow.drafts import (
    STATUS_APPROVED,
    STATUS_PUBLISHED,
    STATUS_REJECTED,
    Draft,
    DraftStore,
)
from src.workflow.history import History


def build_parser() -> argparse.ArgumentParser:
    """Define all commands and their options."""
    parser = argparse.ArgumentParser(
        prog="main.py",
        description="Research, draft, review, and (only on approval) publish "
                    "answers on Reddit and Quora.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # ---- research: find posts/questions and draft answers (never posts) ----
    research = sub.add_parser("research", help="Find posts/questions and draft answers")
    research.add_argument("--query", default=None,
                          help="What to search for. Defaults to your config 'topic'.")
    research.add_argument("--platform", choices=["reddit", "quora", "both"], default="both")
    research.add_argument("--limit", type=int, default=None,
                          help="Max results per platform. Defaults to config 'search_limit'.")

    # ---- drafts: review the proposed answers ----
    drafts = sub.add_parser("drafts", help="Review and approve/reject drafts")
    drafts_sub = drafts.add_subparsers(dest="drafts_action", required=True)
    d_list = drafts_sub.add_parser("list", help="List drafts (optionally by status)")
    d_list.add_argument("--status", default=None,
                        help="Filter: pending, approved, rejected, or published.")
    d_show = drafts_sub.add_parser("show", help="Show one draft in full")
    d_show.add_argument("--id", required=True)
    d_approve = drafts_sub.add_parser("approve", help="Approve a draft for publishing")
    d_approve.add_argument("--id", required=True)
    d_reject = drafts_sub.add_parser("reject", help="Reject a draft")
    d_reject.add_argument("--id", required=True)

    # ---- publish: post APPROVED drafts (only when dry_run is false) ----
    publish = sub.add_parser("publish", help="Publish approved drafts")
    publish.add_argument("--id", default=None,
                         help="Publish just this draft. Omit to publish ALL approved drafts.")

    # ---- history: see what has been answered ----
    sub.add_parser("history", help="Show the record of answered posts")

    # ---- lower-level direct actions ----
    reddit = sub.add_parser("reddit", help="Direct Reddit actions")
    reddit_actions = reddit.add_subparsers(dest="action", required=True)
    r_search = reddit_actions.add_parser(
        "search", help="Search and SAVE posts only (no replies, no drafts)")
    r_search.add_argument("--query", required=True)
    r_search.add_argument("--limit", type=int, default=20)
    r_search.add_argument("--sort", default="new",
                          choices=["new", "relevance", "top", "hot", "comments"],
                          help="'new' = most recent (default).")
    r_search.add_argument("--out", default=None,
                          help="Where to save results. Default: data/reddit_search_results.json")
    r_post = reddit_actions.add_parser("post", help="Submit a text post")
    r_post.add_argument("--subreddit", required=True)
    r_post.add_argument("--title", required=True)
    r_post.add_argument("--body", default="")
    r_comment = reddit_actions.add_parser("comment", help="Comment on a post")
    r_comment.add_argument("--post-id", required=True)
    r_comment.add_argument("--text", required=True)

    quora = sub.add_parser("quora", help="Direct Quora actions")
    quora_actions = quora.add_subparsers(dest="action", required=True)
    q_answer = quora_actions.add_parser("answer", help="Answer a question")
    q_answer.add_argument("--url", required=True)
    q_answer.add_argument("--text", required=True)

    return parser


# ---------------------------------------------------------------------------
# Command handlers
# ---------------------------------------------------------------------------
def _research(args, config: Config) -> None:
    """Search each platform, draft an answer for each result, and save drafts.
    This NEVER posts anything."""
    log = get_logger(__name__)
    from src.ai.answer_generator import AnswerGenerator

    query = args.query or config.topic
    limit = args.limit or config.search_limit
    store = DraftStore()
    history = History()
    generator = AnswerGenerator(config)

    found: list[tuple[str, dict]] = []  # (platform, result)

    if args.platform in ("reddit", "both"):
        from src.reddit.reddit_bot import RedditBot
        try:
            for result in RedditBot(config).search(query, limit):
                found.append(("reddit", result))
        except ConfigError as error:
            log.warning("Skipping Reddit search: %s", error)

    if args.platform in ("quora", "both"):
        from src.quora.quora_bot import QuoraBot
        for result in QuoraBot(config).search_questions(query, limit):
            found.append(("quora", result))

    new_count = 0
    for platform, result in found:
        source_id = result["id"]
        # Skip anything we've already drafted or already answered.
        if store.exists_for_source(platform, source_id) or history.is_answered(platform, source_id):
            log.info("Skipping already-seen %s post: %s", platform, result["title"][:60])
            continue

        log.info("Drafting answer for %s: %s", platform, result["title"][:80])
        answer = generator.generate(result["title"], result.get("body", ""))

        draft = Draft(
            id=f"{platform}-{source_id}",
            platform=platform,
            source_id=source_id,
            source_url=result["url"],
            source_title=result["title"],
            question=f"{result['title']}\n\n{result.get('body', '')}".strip(),
            answer=answer,
        )
        store.save(draft)
        new_count += 1

    log.info("Research complete. %d new draft(s) created. "
             "Review them with: python main.py drafts list", new_count)


def _drafts(args) -> None:
    """Handle drafts list/show/approve/reject."""
    log = get_logger(__name__)
    store = DraftStore()

    if args.drafts_action == "list":
        drafts = store.list_drafts(status=args.status)
        if not drafts:
            print("No drafts found. Run 'python main.py research' first.")
            return
        print(f"\n{'ID':<28} {'PLATFORM':<8} {'STATUS':<10} TITLE")
        print("-" * 80)
        for d in drafts:
            print(f"{d.id:<28} {d.platform:<8} {d.status:<10} {d.source_title[:40]}")
        print(f"\n{len(drafts)} draft(s). Use 'drafts show --id <ID>' to read one.\n")

    elif args.drafts_action == "show":
        draft = store.get(args.id)
        if not draft:
            log.error("No draft with id '%s'. Try 'drafts list'.", args.id)
            return
        print("\n" + "=" * 70)
        print(f"ID:       {draft.id}")
        print(f"Platform: {draft.platform}")
        print(f"Status:   {draft.status}")
        print(f"Source:   {draft.source_url}")
        print(f"Title:    {draft.source_title}")
        print("-" * 70)
        print("QUESTION:\n" + draft.question)
        print("-" * 70)
        print("DRAFTED ANSWER (edit the file in drafts/ to change it):\n" + draft.answer)
        print("=" * 70 + "\n")

    elif args.drafts_action == "approve":
        if store.set_status(args.id, STATUS_APPROVED):
            print(f"Approved '{args.id}'. Publish it with: python main.py publish --id {args.id}")

    elif args.drafts_action == "reject":
        if store.set_status(args.id, STATUS_REJECTED):
            print(f"Rejected '{args.id}'.")


def _publish(args, config: Config, limiter: RateLimiter) -> None:
    """Publish APPROVED drafts. Only actually posts when dry_run is false."""
    log = get_logger(__name__)
    store = DraftStore()
    history = History()

    if args.id:
        draft = store.get(args.id)
        targets = [draft] if draft else []
        if draft and draft.status != STATUS_APPROVED:
            log.warning("Draft '%s' is '%s', not 'approved'. Approve it first.",
                        draft.id, draft.status)
            return
    else:
        targets = store.list_drafts(status=STATUS_APPROVED)

    if not targets:
        print("No approved drafts to publish. Approve some with 'drafts approve --id <ID>'.")
        return

    from src.quora.quora_bot import QuoraBot
    from src.reddit.reddit_bot import RedditBot

    reddit_bot = RedditBot(config, limiter)
    quora_bot = QuoraBot(config, limiter)

    for draft in targets:
        try:
            log.info("Publishing draft '%s' (%s)...", draft.id, draft.platform)
            if draft.platform == "reddit":
                reddit_bot.add_comment(draft.source_id, draft.answer)
            elif draft.platform == "quora":
                quora_bot.answer_question(draft.source_url, draft.answer)

            if not config.dry_run:
                store.set_status(draft.id, STATUS_PUBLISHED)
                history.add(draft.platform, draft.source_id, draft.source_url,
                            draft.source_title)
        except RateLimitExceeded as error:
            log.warning("Stopping publish early: %s", error)
            break


def _history() -> None:
    """Print the answered-posts history."""
    entries = History().all()
    if not entries:
        print("No answered posts yet.")
        return
    print(f"\n{'WHEN':<20} {'PLATFORM':<8} TITLE")
    print("-" * 70)
    for e in entries:
        print(f"{e['published_at']:<20} {e['platform']:<8} {e['source_title'][:40]}")
    print(f"\n{len(entries)} answered post(s).\n")


def _reddit_search(args, config: Config) -> None:
    """Search Reddit and SAVE the posts to a JSON file. Never replies or drafts."""
    from src.reddit.reddit_bot import RedditBot

    log = get_logger(__name__)
    out_path = Path(args.out) if args.out else (PROJECT_ROOT / "data" / "reddit_search_results.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    bot = RedditBot(config)
    have_keys = all([
        config.reddit_client_id, config.reddit_client_secret,
        config.reddit_username, config.reddit_password,
    ])
    try:
        if have_keys:
            # Use the official API (more reliable, higher limits) when keys exist.
            posts = bot.search(args.query, limit=args.limit, sort=args.sort)
        else:
            # No keys? Fall back to the public, no-login search so it still works.
            log.info("No Reddit API keys found in .env — using the public (no-login) search.")
            posts = bot.search_public(args.query, limit=args.limit, sort=args.sort)
    except Exception as error:  # noqa: BLE001 - show a friendly message, not a traceback
        log.error("Could not reach Reddit: %s", error)
        print(
            "\nCould not reach Reddit. Common causes:\n"
            "  - No internet connection.\n"
            "  - Reddit is rate-limiting you (wait a minute and try again).\n"
            "  - Your network blocks reddit.com.\n"
            "If this keeps happening, try adding Reddit API keys to your .env file.\n"
        )
        return

    record = {
        "query": args.query,
        "sort": args.sort,
        "count": len(posts),
        "fetched_at": datetime.now().isoformat(timespec="seconds"),
        "posts": posts,
    }
    out_path.write_text(json.dumps(record, indent=2), encoding="utf-8")

    # Show the posts (the user asked to see them), but never reply to any.
    print(f"\nSaved {len(posts)} post(s) for query '{args.query}' (sort={args.sort}) -> {out_path}\n")
    print(f"{'#':<3} {'SUBREDDIT':<20} {'SCORE':>5}  TITLE")
    print("-" * 80)
    for i, p in enumerate(posts, start=1):
        print(f"{i:<3} r/{p['subreddit'][:17]:<18} {p.get('score', 0):>5}  {p['title'][:46]}")
    print(f"\nFull details (links, authors, comments) are in {out_path}\n")
    log.info("Saved %d post(s) to %s. Nothing was posted.", len(posts), out_path)


def _reddit_direct(args, config: Config, limiter: RateLimiter) -> None:
    from src.reddit.reddit_bot import RedditBot
    bot = RedditBot(config, limiter)
    if args.action == "post":
        bot.submit_post(args.subreddit, args.title, args.body)
    elif args.action == "comment":
        bot.add_comment(args.post_id, args.text)


def _quora_direct(args, config: Config, limiter: RateLimiter) -> None:
    from src.quora.quora_bot import QuoraBot
    bot = QuoraBot(config, limiter)
    if args.action == "answer":
        bot.answer_question(args.url, args.text)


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
                 "Set dry_run: false in config.yaml when you're ready to publish.")

    limiter = RateLimiter(config.rate_limit)

    try:
        if args.command == "research":
            _research(args, config)
        elif args.command == "drafts":
            _drafts(args)
        elif args.command == "publish":
            _publish(args, config, limiter)
        elif args.command == "history":
            _history()
        elif args.command == "reddit":
            if args.action == "search":
                _reddit_search(args, config)
            else:
                _reddit_direct(args, config, limiter)
        elif args.command == "quora":
            _quora_direct(args, config, limiter)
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
