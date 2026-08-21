# Paper Digest Bot

*[한국어 README](README.ko.md)*

A personalized daily AI-paper digest delivered to your Slack, powered by [Hermes Agent](https://github.com/NousResearch/hermes-agent). Every weekday morning it scans trending papers (alphaXiv, Hugging Face Daily Papers), picks 3–5 that match **your** research interests, and posts each one as a Slack message with a concept figure and a Twitter-thread-style explainer in the thread. React with 👍 / 👎 / ❤️ and it updates its picture of your interests for the next run.

<!-- TODO: add screenshot of a digest message + thread -->

## How it works

```mermaid
flowchart LR
    A[Hermes cron<br/>weekdays 08:30] --> B[collect reactions<br/>from past messages]
    B --> C[update<br/>interests.md]
    C --> D[fetch trending<br/>alphaXiv · HF Daily]
    D --> E[dedup against<br/>sent-papers.jsonl]
    E --> F[select 3–5 papers<br/>by interest match]
    F --> G[post to Slack<br/>+ figure + thread]
    G --> H[record message ts]
    H -.next morning.-> B
```

Key design choices:

- **The agent posts through its own script** (`scripts/post_digest.py`), not through Hermes cron delivery. This is what makes the feedback loop possible: the script returns each message's `ts`, which is recorded and later used to poll reactions.
- **Reactions are batch-polled** (`scripts/collect_reactions.py`) at the start of each run — no always-listening event handler needed. (Hermes' Slack adapter currently ignores reaction events, so polling is the reliable path.)
- **All state is plain files** (`state/*.jsonl`, `profile/interests.md`) that the agent reads and edits directly. You can inspect or correct any of it with a text editor.
- **Exploration seeds**: papers ranked top-3 on HF Daily or alphaXiv are always shared even outside your interests (marked 🌱) — react positively and the topic gets added to your profile.
- **Influence bonus**: papers mentioned by X accounts you list in `profile/config.md` (e.g. @karpathy, @omarsar0) get a ranking boost.
- Rankings are read for the most recent *completed* UTC day, so you always get a finalized list, not one still in progress.
- Saturday runs post a weekly digest sourced externally: highlights from recently ended conferences, plus picks from curated roundups (DAIR.AI *Top AI Papers of the Week*, TuringPost, …) — papers you already saw during the week get a fresh recap.

## Teaching it your taste

React to any digest message — the bot reads these at the start of the next run and
updates its interest profile accordingly:

| Reaction | Meaning | Weight |
|---|---|---|
| ❤️ 🔥 🤩 💯 | strong interest — more of this topic | +2 |
| 👍 👏 🙌 ⭐ | interest | +1 |
| 👀 🔖 | want to read — good candidate for a weekly-digest recap | +1 |
| 👎 😴 🥱 | not interested | −1 |
| ❌ 🚫 | stop this topic — pushed toward the low-interest list | −2 |

## Prerequisites

- Linux/macOS machine that stays on (the Hermes gateway runs as a service)
- Python 3.11+ (installed by Hermes) — the bot's own scripts are stdlib-only, no pip installs
- An [OpenRouter](https://openrouter.ai) API key (or any provider Hermes supports)
- A Slack workspace where you can create an app

## Setup (~15 minutes)

### 1. Install Hermes Agent

```bash
curl -fsSL https://hermes-agent.nousresearch.com/install.sh | bash -s -- --non-interactive --skip-browser
```

`--skip-browser` is fine: figure extraction uses this repo's own script, not a browser.

### 2. Configure the model

```bash
hermes config set OPENROUTER_API_KEY sk-or-...
hermes config set model openai/gpt-5.5
```

Optionally add a fallback in `~/.hermes/config.yaml`:

```yaml
fallback_providers:
  - provider: openrouter
    model: anthropic/claude-opus-4.8
```

### 3. Create the Slack app

```bash
hermes slack manifest --write
```

Go to [api.slack.com/apps](https://api.slack.com/apps) → **Create New App → From an app manifest** → paste `~/.hermes/slack-manifest.json`. Then:

- **OAuth & Permissions → Scopes** → add **`reactions:read`** (the Hermes manifest doesn't include it, but the feedback loop needs it)
- **Install App** → copy the Bot Token (`xoxb-...`)
- **Basic Information → App-Level Tokens** → generate one with the `connections:write` scope → copy the App Token (`xapp-...`)

Add to `~/.hermes/.env` (each on its own line):

```
SLACK_BOT_TOKEN=xoxb-...
SLACK_APP_TOKEN=xapp-...
SLACK_ALLOWED_USERS=U...        # your Slack member ID
```

Create a channel (e.g. `#daily-papers`), `/invite` the bot, and note the channel ID (channel details → bottom of the About tab).

### 4. Clone and personalize this repo

```bash
git clone https://github.com/yukyeongleee/paper-digest-bot && cd paper-digest-bot
cp profile/config.example.md   profile/config.md      # set your channel ID, emoji per group, tone
cp profile/interests.example.md profile/interests.md  # replace with YOUR research interests
cp SOUL.example.md ~/.hermes/SOUL.md                  # agent personality (optional but recommended)
```

**Running the bot in Korean?** Every instruction file ships in both languages. Use the `.ko.md`
variants instead, and copy the Korean rules to `.hermes.md`, which Hermes loads *in place of*
`AGENTS.md`:

```bash
cp AGENTS.ko.md .hermes.md
cp profile/config.example.ko.md   profile/config.md
cp profile/interests.example.ko.md profile/interests.md
cp SOUL.example.ko.md ~/.hermes/SOUL.md
```

All personalized files (`profile/config.md`, `profile/interests.md`, `.hermes.md`) are
gitignored — your interests stay private even if you fork publicly, and `git pull` never
conflicts with them. See **Customization** below.

### 5. Start the gateway and register the cron jobs

```bash
hermes gateway install        # installs a systemd user service (or launchd on macOS)
hermes cron create "10 9 * * 1-5" \
  "Perform today's paper digest mission. The procedure, message format, and delivery method are defined in AGENTS.md in this workdir. Execute the 'Mission' section of AGENTS.md exactly, step by step from 1. Send ONLY via scripts/post_digest.py." \
  --name daily-papers-digest --workdir "$(pwd)" --deliver local
hermes cron create "0 9 * * 6" \
  "Perform the weekly digest mission. Follow the 'Weekly digest' procedure defined in AGENTS.md in this workdir. Send ONLY via scripts/post_digest.py." \
  --name weekly-digest --workdir "$(pwd)" --deliver local
```

### 6. Test

```bash
hermes cron run daily-papers-digest
```

Watch your channel. First run has no reaction history, so it selects purely from `interests.md`.

## Customization

| File | What to change | Effort |
|---|---|---|
| `profile/interests.md` | Your interest groups, keywords, and a **low-interest** list (this matters a lot for selection quality) | required, ~5 min |
| `profile/config.md` | Slack channel ID, group→emoji mapping, output language, thread tone | required, ~2 min |
| `AGENTS.md` | Message templates, thread structure, sources, hard rules | optional |
| `~/.hermes/SOUL.md` | Agent personality across all its tasks | optional |
| cron schedules | `hermes cron edit` | optional |

The core contract (don't break these): the agent must post via `scripts/post_digest.py` and record the returned `ts` into `state/sent-papers.jsonl` — that's what powers dedup and the reaction feedback loop.

## Optional: connect Zotero

Off by default — skip this entirely if you don't use Zotero. When connected, the daily run
adds a few extra candidates that match **your Zotero library** (via embeddings), on top of the
trending sources. Setup is one paste:

```bash
python3 scripts/zotero_setup.py     # or just tell Hermes: "connect my Zotero"
```

It opens the key page, takes a **read-only** API key (your user ID is auto-detected), verifies
the connection, and writes the credentials to `~/.hermes/.env`. Privacy: your library's titles
and abstracts are sent to OpenRouter for embedding. See the **Zotero adapter** block in
`profile/config.example.md` for optional tunables. The daily agent only *reads* these keys —
`zotero_setup.py` is the only thing that writes them.

## Troubleshooting

- **Figure appears mid-thread instead of first** — `post_digest.py` waits (best-effort, up to 30 s) for Slack's async file share to land before posting the next comment. Under an unusually slow share the figure can still land late; if you modify the script, keep that wait.
- **`not_in_channel` errors** — `/invite` the bot to the channel.
- **Cron didn't fire** — check the gateway is running (`systemctl --user status hermes-gateway`) and `hermes cron list` for the next-run time. If `systemctl --user` can't connect, try `XDG_RUNTIME_DIR=/run/user/$(id -u) systemctl --user ...`.
- **Same paper posted twice** — check `state/sent-papers.jsonl` wasn't deleted; it is the dedup source of truth.
- **Reactions not affecting selection** — reactions are read at the *start of the next run*, and only for messages listed in `sent-papers.jsonl` (last 7 days). If `collect_reactions.py` prints `missing_scope`, add the `reactions:read` scope and reinstall the Slack app.
- **macOS: `SSL: CERTIFICATE_VERIFY_FAILED` on first send** — the scripts use stdlib `urllib`, which relies on your Python's CA bundle. A python.org Python ships a certificate installer but does not run it automatically, so until you do, the first Slack/arXiv HTTPS call fails with `unable to get local issuer certificate`. Fix it by installing the bundle for your Python: run `"/Applications/Python 3.x/Install Certificates.command"` (adjust the version), or `python3 -m pip install certifi`. Then re-run.

## Repo layout

```
AGENTS.md                  # operating rules the agent follows every run (English)
AGENTS.ko.md               # same rules in Korean → copy to .hermes.md to activate
SOUL.example.md            # agent personality → copy to ~/.hermes/SOUL.md   (.ko.md variant available)
profile/
  config.example.md        # → copy to config.md (channel, emoji, tone)      (.ko.md variant available)
  interests.example.md     # → copy to interests.md (your interests)         (.ko.md variant available)
scripts/
  post_digest.py           # posts message + figure + thread, returns ts
  collect_reactions.py     # polls reactions on recent messages
  extract_figure.py        # pulls the concept figure from arXiv HTML
  zotero_source.py         # (optional) library-relevant arXiv candidates via embeddings
  zotero_setup.py          # (optional) one-time Zotero connect helper
state/                     # runtime state (gitignored): sent log, feedback log, figures
```

Personalized copies (`profile/config.md`, `profile/interests.md`, `.hermes.md`) are gitignored.

## Coming soon

- **AI News digest** — a second channel for trending issues (big-tech blogs, HN, X), not just papers
- **Conference signals** — acceptance / spotlight / oral info as a ranking input
- **`post_digest.py --dry-run`** — validate payloads without a Slack workspace (for contributors)
- **`scripts/doctor.py`** — checks your `profile/config.md` against the latest example and flags missing settings after upgrades
- **More search backends** — optional Brave/Tavily keys for higher-quality web search

Ideas and PRs welcome — open an issue.

## License

[MIT](LICENSE)
