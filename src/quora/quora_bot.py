"""
quora_bot.py
============

Quora does **not** offer an official API, so to automate it we drive a real web
browser using **Playwright**. The bot logs in with your account and posts an
answer to a question.

IMPORTANT NOTES FOR BEGINNERS:
  - Web pages change their layout often. If Quora updates its site, the little
    text "selectors" below (the parts that find buttons and boxes) may need
    updating. This is normal for browser automation.
  - The first time you log in, set `headless: false` in config.yaml so you can
    SEE the browser and solve any captcha by hand. Your session is saved to a
    folder so you usually won't have to log in every time.
  - Respect Quora's Terms of Service and use this sparingly.

Everything respects `config.dry_run`: in dry-run we open nothing and only log.
"""

from __future__ import annotations

from pathlib import Path

from src.config import Config, PROJECT_ROOT
from src.logger import get_logger
from src.rate_limiter import RateLimiter

log = get_logger(__name__)

# Where we save the logged-in browser session so you don't re-login every time.
SESSION_DIR = PROJECT_ROOT / ".quora_session"

QUORA_LOGIN_URL = "https://www.quora.com/"


class QuoraBot:
    def __init__(self, config: Config, limiter: RateLimiter | None = None) -> None:
        self._config = config
        self._limiter = limiter or RateLimiter(config.rate_limit)

    def search_questions(self, query: str, limit: int = 5) -> list[dict]:
        """
        Search Quora (read-only) for questions matching `query`. This opens a
        browser, goes to Quora's search page, and collects question links. It
        does NOT post anything. Returns a list of dictionaries:

            {"id", "title", "body", "url"}

        Note: Quora's layout changes often and may require you to be logged in,
        so this is best-effort. If it finds nothing, try running with
        `headless: false` in config.yaml to watch what happens.
        """
        from urllib.parse import quote_plus

        from playwright.sync_api import sync_playwright  # noqa: WPS433

        SESSION_DIR.mkdir(parents=True, exist_ok=True)
        search_url = f"https://www.quora.com/search?q={quote_plus(query)}&type=question"
        log.info("Searching Quora for %r ...", query)

        results: list[dict] = []
        with sync_playwright() as playwright:
            context = playwright.chromium.launch_persistent_context(
                user_data_dir=str(SESSION_DIR),
                headless=self._config.quora_headless,
            )
            context.set_default_timeout(self._config.quora_timeout_ms)
            page = context.pages[0] if context.pages else context.new_page()
            try:
                self._ensure_logged_in(page)
                page.goto(search_url, wait_until="domcontentloaded")
                page.wait_for_timeout(3000)  # let results load

                # Question links on Quora point at /Question-Title URLs.
                seen: set[str] = set()
                for link in page.locator("a[href*='/']").all():
                    href = link.get_attribute("href") or ""
                    text = (link.inner_text() or "").strip()
                    # Heuristic: real question links end with '?' in their text
                    # and aren't navigation/profile links.
                    if not text.endswith("?") or href in seen:
                        continue
                    full_url = href if href.startswith("http") else f"https://www.quora.com{href}"
                    seen.add(href)
                    results.append({"id": href.strip("/"), "title": text, "body": "", "url": full_url})
                    if len(results) >= limit:
                        break
            except Exception as error:  # noqa: BLE001
                log.error("Quora search failed: %s", error)
            finally:
                context.close()

        log.info("Found %d Quora question(s).", len(results))
        return results

    def answer_question(self, url: str, text: str) -> bool:
        """
        Post an answer containing `text` to the Quora question at `url`.

        Returns True if an answer was submitted, False in dry-run (or on a
        recoverable problem, which is also logged).
        """
        self._limiter.register_action()

        if self._config.dry_run:
            log.info("[DRY-RUN] Would answer Quora question %s | text=%r", url, text)
            return False

        # Import Playwright here so the project imports fine without it installed.
        from playwright.sync_api import sync_playwright  # noqa: WPS433

        SESSION_DIR.mkdir(parents=True, exist_ok=True)
        self._limiter.wait()

        with sync_playwright() as playwright:
            # A "persistent context" remembers cookies/login between runs.
            context = playwright.chromium.launch_persistent_context(
                user_data_dir=str(SESSION_DIR),
                headless=self._config.quora_headless,
            )
            context.set_default_timeout(self._config.quora_timeout_ms)
            page = context.pages[0] if context.pages else context.new_page()

            try:
                self._ensure_logged_in(page)
                self._submit_answer(page, url, text)
                log.info("Answer submitted to %s", url)
                return True
            except Exception as error:  # noqa: BLE001 - log and fail gracefully
                log.error("Failed to answer on Quora: %s", error)
                return False
            finally:
                context.close()

    # ------------------------------------------------------------------ #
    # Internal helpers
    # ------------------------------------------------------------------ #
    def _ensure_logged_in(self, page) -> None:
        """Log in only if the saved session isn't already authenticated."""
        page.goto(QUORA_LOGIN_URL, wait_until="domcontentloaded")

        # If a login email field is visible, we're not logged in yet.
        email_field = page.locator('input[type="email"]').first
        if email_field.count() == 0 or not email_field.is_visible():
            log.info("Existing Quora session detected; skipping login.")
            return

        self._config.require_quora()
        log.info("Logging into Quora as %s ...", self._config.quora_email)

        email_field.fill(self._config.quora_email)
        page.locator('input[type="password"]').first.fill(self._config.quora_password)
        # The login button text can vary; this matches a button containing "Login".
        page.get_by_role("button", name="Login").first.click()
        page.wait_for_load_state("networkidle")
        log.info("Login submitted. If a captcha appears, solve it in the browser window.")

    def _submit_answer(self, page, url: str, text: str) -> None:
        """Open the question and post the answer text."""
        page.goto(url, wait_until="domcontentloaded")

        # Click the "Answer" button to open the editor.
        page.get_by_role("button", name="Answer").first.click()

        # Type the answer into the editor area, then submit.
        editor = page.locator('[contenteditable="true"]').first
        editor.click()
        editor.type(text)

        page.get_by_role("button", name="Post").first.click()
        page.wait_for_load_state("networkidle")
