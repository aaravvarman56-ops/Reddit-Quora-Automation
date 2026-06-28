"""
reddit_bot.py
=============

All Reddit actions live here. We use **PRAW** (the Python Reddit API Wrapper),
which talks to Reddit's official API. This is the supported, allowed way to
automate Reddit, as long as you follow Reddit's API terms and each subreddit's
rules.

Actions provided:
  - submit_post(...)  : create a text post in a subreddit
  - add_comment(...)  : reply to an existing post
  - monitor(...)      : scan a subreddit's newest posts for a keyword

Every action respects:
  - `config.dry_run`     -> if True, we only LOG what we would do, never post.
  - the `RateLimiter`    -> pauses between actions and caps total actions.
"""

from __future__ import annotations

from src.config import Config
from src.logger import get_logger
from src.rate_limiter import RateLimiter

log = get_logger(__name__)


class RedditBot:
    def __init__(self, config: Config, limiter: RateLimiter | None = None) -> None:
        self._config = config
        self._limiter = limiter or RateLimiter(config.rate_limit)
        self._reddit = None  # the PRAW client; created lazily on first use.

    # ------------------------------------------------------------------ #
    # Connection
    # ------------------------------------------------------------------ #
    def _client(self):
        """
        Create (once) and return the authenticated PRAW client.

        We import praw *inside* this method so the whole project can still be
        imported (and tested) even if praw isn't installed yet.
        """
        if self._reddit is not None:
            return self._reddit

        self._config.require_reddit()  # clear error if secrets are missing

        import praw  # noqa: WPS433 (intentional local import)

        log.info("Connecting to Reddit as u/%s ...", self._config.reddit_username)
        self._reddit = praw.Reddit(
            client_id=self._config.reddit_client_id,
            client_secret=self._config.reddit_client_secret,
            username=self._config.reddit_username,
            password=self._config.reddit_password,
            user_agent=self._config.reddit_user_agent,
        )
        # A quick check that credentials work; raises if they don't.
        me = self._reddit.user.me()
        log.info("Connected successfully. Logged in as u/%s", me)
        return self._reddit

    # ------------------------------------------------------------------ #
    # Actions
    # ------------------------------------------------------------------ #
    def submit_post(self, subreddit: str, title: str, body: str) -> str | None:
        """
        Submit a self (text) post. Returns the new post's ID, or None in dry-run.
        """
        self._limiter.register_action()
        if self._config.dry_run:
            log.info(
                "[DRY-RUN] Would submit to r/%s | title=%r | body=%r",
                subreddit, title, body,
            )
            return None

        self._limiter.wait()
        submission = self._client().subreddit(subreddit).submit(title=title, selftext=body)
        log.info("Posted to r/%s. URL: https://reddit.com%s", subreddit, submission.permalink)
        return submission.id

    def add_comment(self, post_id: str, text: str) -> str | None:
        """
        Add a comment to a post identified by its ID (e.g. 'abc123').
        Returns the new comment's ID, or None in dry-run.
        """
        self._limiter.register_action()
        if self._config.dry_run:
            log.info("[DRY-RUN] Would comment on post %s | text=%r", post_id, text)
            return None

        self._limiter.wait()
        submission = self._client().submission(id=post_id)
        comment = submission.reply(text)
        log.info("Commented on post %s. Comment ID: %s", post_id, comment.id)
        return comment.id

    def search(self, query: str, limit: int = 5, sort: str = "relevance") -> list[dict]:
        """
        Search Reddit (read-only) for posts matching `query`. This does NOT post
        anything — it only reads. Returns a list of plain dictionaries:

            {"id", "title", "body", "url", "subreddit", "author", "score",
             "num_comments", "created_utc"}

        `sort` controls ordering. Use "new" for the most RECENT posts, or
        "relevance" (default), "top", "hot", or "comments".
        """
        log.info("Searching Reddit for %r (up to %d results, sort=%s)...", query, limit, sort)
        results: list[dict] = []
        # subreddit("all") + .search() queries the whole site.
        for post in self._client().subreddit("all").search(query, sort=sort, limit=limit):
            results.append(
                {
                    "id": post.id,
                    "title": post.title,
                    "body": post.selftext or "",
                    "url": f"https://reddit.com{post.permalink}",
                    "subreddit": str(post.subreddit),
                    "author": str(post.author),
                    "score": post.score,
                    "num_comments": post.num_comments,
                    "created_utc": post.created_utc,
                }
            )
        log.info("Found %d Reddit post(s).", len(results))
        return results

    def search_public(self, query: str, limit: int = 20, sort: str = "new") -> list[dict]:
        """
        Search Reddit WITHOUT any API key, using Reddit's public JSON endpoint.

        This is read-only and needs no login at all — it's the easiest option
        if you can't (or don't want to) create Reddit API keys. It just needs an
        internet connection. Returns the same dictionaries as `search()`.

        Note: Reddit asks bots to send a descriptive "User-Agent". We send the
        one from your config (REDDIT_USER_AGENT) or a sensible default.
        """
        import json as _json
        import urllib.parse
        import urllib.request

        params = urllib.parse.urlencode(
            {"q": query, "sort": sort, "limit": limit, "type": "link"}
        )
        url = f"https://www.reddit.com/search.json?{params}"
        user_agent = self._config.reddit_user_agent or "reddit-quora-automation/1.0"
        log.info("Searching Reddit (public, no login) for %r (sort=%s)...", query, sort)

        request = urllib.request.Request(url, headers={"User-Agent": user_agent})
        with urllib.request.urlopen(request, timeout=30) as response:
            data = _json.load(response)

        results: list[dict] = []
        for child in data.get("data", {}).get("children", []):
            post = child.get("data", {})
            results.append(
                {
                    "id": post.get("id", ""),
                    "title": post.get("title", ""),
                    "body": post.get("selftext", "") or "",
                    "url": "https://reddit.com" + post.get("permalink", ""),
                    "subreddit": post.get("subreddit", ""),
                    "author": post.get("author", ""),
                    "score": post.get("score", 0),
                    "num_comments": post.get("num_comments", 0),
                    "created_utc": post.get("created_utc", 0),
                }
            )
        log.info("Found %d Reddit post(s).", len(results))
        return results

    def monitor(self, subreddit: str, keyword: str) -> list[str]:
        """
        Scan the newest posts in a subreddit for `keyword` (case-insensitive) in
        the title or body. Logs each match and, if `auto_reply_text` is set in
        config and dry-run is off, replies to it.

        Returns the list of matching post IDs.
        """
        keyword_lower = keyword.lower()
        limit = self._config.reddit_monitor_limit
        log.info("Monitoring r/%s for keyword %r (newest %d posts)...",
                 subreddit, keyword, limit)

        matches: list[str] = []
        for post in self._client().subreddit(subreddit).new(limit=limit):
            haystack = f"{post.title}\n{post.selftext}".lower()
            if keyword_lower in haystack:
                matches.append(post.id)
                log.info("MATCH: '%s' -> https://reddit.com%s", post.title, post.permalink)

                reply = self._config.reddit_auto_reply_text
                if reply:
                    self.add_comment(post.id, reply)

        log.info("Monitoring complete. %d matching post(s) found.", len(matches))
        return matches
