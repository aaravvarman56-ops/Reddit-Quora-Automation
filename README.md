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

| Feature | Reddit | Quora |
|---|---|---|
| Log in safely | ✅ Official API | ✅ Browser session |
| Submit a post / answer | ✅ | ✅ |
| Add a comment | ✅ | — |
| Monitor a topic for new content | ✅ | — |
| Dry-run (test without posting) | ✅ | ✅ |
| Rate limiting (avoid bans) | ✅ | ✅ |
| Logging to a file | ✅ | ✅ |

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

The entry point is `main.py`. You tell it which platform and action to run.

> 💡 Keep `dry_run: true` in `config.yaml` for your first runs. The bot will log
> exactly what it *would* do, without touching Reddit or Quora.

### See all available commands
```bash
python main.py --help
```

### Reddit examples
```bash
# Submit a text post to a subreddit
python main.py reddit post --subreddit test --title "Hello" --body "My first automated post"

# Add a comment to a post (by its URL or ID)
python main.py reddit comment --post-id abc123 --text "Great post!"

# Monitor a subreddit for new posts containing a keyword
python main.py reddit monitor --subreddit learnpython --keyword "beginner"
```

### Quora examples
```bash
# Post an answer to a question (by its URL)
python main.py quora answer --url "https://www.quora.com/some-question" --text "My helpful answer"
```

### Run from a file (batch mode)
You can queue up several posts in `data/posts.example.json` and run them all.
See that file for the format.

---

## Project structure explained

```
Reddit-Quora-Automation/
├── README.md              ← you are here
├── requirements.txt       ← list of Python libraries to install
├── .env.example           ← template for your secrets
├── config.example.yaml    ← template for your settings
├── .gitignore             ← tells git which files to never upload
├── main.py                ← the program you run; reads commands and dispatches
├── src/                   ← all the actual code lives here
│   ├── config.py          ← loads & validates .env and config.yaml
│   ├── logger.py          ← sets up logging to screen + logs/app.log
│   ├── reddit/
│   │   └── reddit_bot.py  ← all Reddit actions (post, comment, monitor)
│   └── quora/
│       └── quora_bot.py   ← all Quora actions (login, answer)
├── data/
│   └── posts.example.json ← example batch of posts to queue
├── logs/                  ← run logs are written here automatically
└── tests/
    └── test_config.py     ← a small automated test you can run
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

**Q: How do I stop a running bot?**
Press `Ctrl + C` in the terminal.
