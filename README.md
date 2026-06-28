# Reddit & Quora Automation

A beginner-friendly Python toolkit for automating posts and comments on **Reddit**
(via the official Reddit API) and **Quora** (via browser automation).

> ⚠️ **Read this first — please be responsible.**
> Automation can violate platform rules if misused. This project is built for
> *legitimate* use: scheduling your own content, monitoring topics you care
> about, and saving time on repetitive tasks. **Do not use it to spam.**
> - Reddit automation uses Reddit's **official API**, which is allowed when you
>   follow the [API Terms](https://www.redditinc.com/policies/data-api-terms)
>   and each subreddit's rules.
> - Quora has **no official API**, so this project uses browser automation.
>   Read [Quora's Terms of Service](https://www.quora.com/about/tos) — automating
>   your account is at your own risk and can get it suspended.
> - **Everything runs in DRY-RUN mode by default.** Nothing is posted for real
>   until you explicitly turn dry-run off. Always test in dry-run first.

---

## Table of contents

1. [What this project does](#what-this-project-does)
2. [Before you start (prerequisites)](#before-you-start-prerequisites)
3. [Step-by-step setup](#step-by-step-setup)
4. [Getting your Reddit API keys](#getting-your-reddit-api-keys)
5. [Configuring the project](#configuring-the-project)
6. [How to run it](#how-to-run-it)
7. [Project structure explained](#project-structure-explained)
8. [Troubleshooting](#troubleshooting)
9. [FAQ](#faq)

---

## What this project does

The main workflow is **research → draft → review → approve → publish**. You stay
in control: the bot finds questions and *drafts* answers, but **nothing is ever
posted until you approve it and explicitly run `publish`.**

```
   research                 drafts                    publish
 ┌──────────┐   saves    ┌──────────────┐  you say  ┌──────────────┐
 │ search   │ ────────▶  │  pending     │  approve  │ posts ONLY   │
 │ Reddit & │  drafts    │  drafts you  │ ────────▶ │ approved     │
 │ Quora,   │            │  review &    │           │ drafts (and  │
 │ draft AI │            │  can edit    │           │ records      │
 │ answers  │            │              │  reject   │ history)     │
 └──────────┘            └──────────────┘ ────────▶ └──────────────┘
```

| Feature | Reddit | Quora |
|---|---|---|
| **Search** for questions about your topic | ✅ Official API | ✅ Browser |
| **Draft** a helpful AI answer (Claude) | ✅ | ✅ |
| **Save drafts** for your review | ✅ | ✅ |
| **Never auto-publish** — waits for approval | ✅ | ✅ |
| **History** of answered posts (no duplicates) | ✅ | ✅ |
| Dry-run (test without posting) | ✅ | ✅ |
| Rate limiting (avoid bans) | ✅ | ✅ |
| Logging to a file | ✅ | ✅ |

> **About the AI answers.** Drafting uses Claude via Anthropic's official API
> (model `claude-opus-4-8`). This needs an API key (see setup). **No key? No
> problem** — the project still works and gives you a fill-in-the-blank template
> to write the answer yourself.

---

## Before you start (prerequisites)

You need three things installed on your computer:

1. **Python 3.9 or newer.** Check by opening a terminal and running:
   ```bash
   python3 --version
   ```
   If you see something like `Python 3.11.4`, you're good. If not, install it
   from [python.org](https://www.python.org/downloads/).

2. **pip** (Python's package installer). It comes with Python. Check:
   ```bash
   python3 -m pip --version
   ```

3. **A Reddit account** (for Reddit features) and/or a **Quora account**
   (for Quora features).

That's it. The setup below installs everything else for you.

---

## Step-by-step setup

Open a terminal, navigate into this project folder, and run these commands
**one at a time**.

### 1. Create a "virtual environment"
A virtual environment is a private box that keeps this project's libraries
separate from the rest of your computer. This avoids version conflicts.

```bash
python3 -m venv venv
```

### 2. Activate the virtual environment
- **macOS / Linux:**
  ```bash
  source venv/bin/activate
  ```
- **Windows (PowerShell):**
  ```powershell
  venv\Scripts\Activate.ps1
  ```

You'll know it worked when your terminal prompt starts with `(venv)`.

### 3. Install the required libraries
```bash
pip install -r requirements.txt
```

### 4. Install the browser for Quora automation
Quora needs a real browser to control. This downloads it:
```bash
playwright install chromium
```

### 5. Create your settings files
Copy the example files to create your real (private) ones:

- **macOS / Linux:**
  ```bash
  cp .env.example .env
  cp config.example.yaml config.yaml
  ```
- **Windows (PowerShell):**
  ```powershell
  copy .env.example .env
  copy config.example.yaml config.yaml
  ```

Now open `.env` and `config.yaml` in a text editor and fill in your details
(see the next sections).

---

## Getting your Reddit API keys

Reddit gives you free API keys. Here's how:

1. Log into Reddit, then go to <https://www.reddit.com/prefs/apps>.
2. Scroll down and click **"are you a developer? create an app..."**.
3. Fill in the form:
   - **name:** anything, e.g. `my-automation`
   - **type:** choose **"script"**
   - **redirect uri:** put `http://localhost:8080` (it won't be used, but it's required)
4. Click **"create app"**.
5. You'll now see your app. Copy these two values:
   - The string under the app name (top-left) — this is your **client ID**.
   - The value labelled **secret** — this is your **client secret**.
6. Put them in your `.env` file along with your Reddit username and password.

## Getting a Claude AI key (optional, for auto-drafting answers)

The bot can draft answers for you using Claude. This is optional.

1. Go to <https://console.anthropic.com/> and sign in.
2. Open **API Keys** and create a new key.
3. Copy it into `ANTHROPIC_API_KEY` in your `.env` file.

If you skip this, `research` still works — it just gives you a template to write
the answer yourself instead of an AI-written draft.

---

## Configuring the project

There are **two** settings files:

### `.env` — your secrets (never share or commit this!)
Holds passwords and API keys. Example:
```
REDDIT_CLIENT_ID=abc123
REDDIT_CLIENT_SECRET=def456
REDDIT_USERNAME=your_reddit_username
REDDIT_PASSWORD=your_reddit_password
QUORA_EMAIL=you@example.com
QUORA_PASSWORD=your_quora_password
ANTHROPIC_API_KEY=sk-ant-...   # optional, for AI-drafted answers
```

### `config.yaml` — your behavior settings (safe to share)
Controls *what* the bot does and *how carefully*. The most important setting:
```yaml
dry_run: true   # true = pretend only. Change to false ONLY when ready to post for real.
```

`.env` and `config.yaml` are both in `.gitignore`, so they will **not** be
uploaded to GitHub by accident.

---

## How to run it

The entry point is `main.py`. Run `python main.py --help` to see all commands.

> 💡 Keep `dry_run: true` in `config.yaml` for your first runs. Even the
> `publish` step will only *pretend* to post until you set `dry_run: false`.

### The everyday workflow (this is the important part)

**Step 1 — Research.** Find posts/questions about your topic and draft answers.
This searches Reddit and Quora and saves drafts. **It never posts anything.**
```bash
# Uses your config 'topic' (Commercial Interior Design) by default:
python main.py research

# Or search for something specific, on one platform:
python main.py research --query "office space planning" --platform reddit --limit 5
```

**Step 2 — Review the drafts.** See what was drafted, and read each one.
```bash
python main.py drafts list                       # see all drafts
python main.py drafts show --id reddit-abc123     # read one in full
```
💡 Each draft is a file in the `drafts/` folder. You can open it in any text
editor and **rewrite the answer yourself** before approving it.

**Step 3 — Approve or reject.** Nothing gets published unless you approve it.
```bash
python main.py drafts approve --id reddit-abc123
python main.py drafts reject  --id quora-xyz789
```

**Step 4 — Publish.** Post your approved drafts. While `dry_run: true`, this
only shows what it *would* post. Set `dry_run: false` to publish for real.
```bash
python main.py publish                 # publish ALL approved drafts
python main.py publish --id reddit-abc123   # or just one
```

**Step 5 — History.** See everything you've answered (so you never repeat one).
```bash
python main.py history
```

### Search and save only (no answers, no replies) — NO API KEY NEEDED
If you just want to collect posts about a topic — without drafting or posting
anything — use `reddit search`. It saves the results to a JSON file and prints
them to the screen.
```bash
# 20 most RECENT posts about a topic, saved to data/reddit_search_results.json:
python main.py reddit search --query "Commercial Interior Design" --limit 20 --sort new
```
- **No Reddit API keys?** No problem — this command uses Reddit's public
  (no-login) search automatically. You only need an internet connection.
- If you *do* have keys in your `.env`, it uses the official API instead
  (more reliable and higher limits).
- `--sort new` = most recent (also: `relevance`, `top`, `hot`, `comments`)
- `--out path.json` = save somewhere else

This command never comments or posts. It only reads and saves.

### Lower-level direct commands (optional)
```bash
python main.py reddit post --subreddit test --title "Hi" --body "Hello"
python main.py reddit comment --post-id abc123 --text "Great post!"
python main.py quora answer --url "https://www.quora.com/..." --text "My answer"
```

---

## Project structure explained

```
Reddit-Quora-Automation/
├── README.md              ← you are here
├── requirements.txt       ← list of Python libraries to install
├── .env.example           ← template for your secrets (keys, passwords)
├── config.example.yaml    ← template for your settings (topic, delays, AI)
├── .gitignore             ← tells git which files to never upload
├── main.py                ← the program you run; reads commands and dispatches
├── src/                   ← all the actual code lives here
│   ├── config.py          ← loads & validates .env and config.yaml
│   ├── logger.py          ← sets up logging to screen + logs/app.log
│   ├── rate_limiter.py    ← human-like delays + a safety cap on actions
│   ├── reddit/
│   │   └── reddit_bot.py  ← Reddit actions (search, comment, post, monitor)
│   ├── quora/
│   │   └── quora_bot.py   ← Quora actions (search, login, answer)
│   ├── ai/
│   │   └── answer_generator.py  ← drafts answers with Claude (or a template)
│   └── workflow/
│       ├── drafts.py      ← save/list/approve drafts (one JSON file each)
│       └── history.py     ← record of answered posts (no duplicates)
├── drafts/                ← your generated drafts land here for review
├── data/
│   └── history.json       ← created automatically as you publish
├── logs/                  ← run logs are written here automatically
└── tests/
    ├── test_config.py     ← tests for config & rate limiting
    └── test_workflow.py   ← tests for the draft/approve workflow
```

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `command not found: python3` | Install Python from python.org. On Windows try `python` instead of `python3`. |
| `ModuleNotFoundError: No module named 'praw'` | You forgot to activate the venv or run `pip install -r requirements.txt`. |
| Reddit `401`/`invalid_grant` | Double-check your `.env` keys, username, and password. Make sure the app type is "script". |
| Quora can't log in | Quora may show a captcha. Run with `headless: false` in config to log in manually once. |
| `playwright` errors | Run `playwright install chromium` again. |

---

## FAQ

**Q: Will this get my account banned?**
Possibly, if you spam. Use realistic delays (already configured), post valuable
content, and respect each platform's rules. Start slow.

**Q: Is the Reddit part allowed?**
Yes — it uses Reddit's official API, which is built for exactly this, as long as
you follow their terms and subreddit rules.

**Q: Is the Quora part allowed?**
Quora doesn't offer an API and its terms restrict automation. Use it at your own
risk and sparingly. This project keeps it optional and dry-run by default.

**Q: Can it post something without me approving it?**
No. `research` only saves drafts. `publish` only posts drafts you have
`approve`d, and only when you run it. With `dry_run: true` even `publish` just
pretends. You are always the final gatekeeper.

**Q: I don't like the AI's draft. Can I change it?**
Yes. Open the draft's file in the `drafts/` folder, edit the `"answer"` text,
save, then `approve` it. Your edited text is what gets posted.

**Q: Do I need the Claude API key?**
No — it's optional. Without it you get a template to write yourself. With it,
answers are drafted for you automatically.

**Q: How do I stop a running bot?**
Press `Ctrl + C` in the terminal.
