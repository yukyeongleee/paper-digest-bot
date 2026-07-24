# Bot Config

Copy this file to `config.md` and edit for your environment.
(`cp profile/config.example.md profile/config.md`)
`config.md` is gitignored, so your personal settings never end up in the repo.

*한국어 버전: `config.example.ko.md`*

## Slack

- Daily channel: `daily-papers` = `C0XXXXXXXXX`  ← replace with your channel ID
- Weekly channel: `weekly-reports` = `C0XXXXXXXXX`  ← replace with your channel ID
- Output language: English

## Interest group ↔ emoji mapping

The emoji shown in front of each message title. Maps 1:1 to the groups in `interests.md`.

- Group A = 🧠
- Group B = 🔬
- Group C = 💻
- Exploration (top-3 seeds outside your interests) = 🌱

## Influence accounts (mention bonus)

Papers mentioned by these X/Twitter accounts get a ranking bonus. Edit to taste.

- @karpathy (Andrej Karpathy)
- @omarsar0 (elvis / DAIR.AI)
- @dair_ai (DAIR.AI)

## Tone guide

Writing style for thread comments. Swap in your own reference style if you like.

- Write like a researcher introducing their own work in a Twitter/Threads thread.
- Plain, warm, direct sentences. No stiff report style.
- Each comment flows naturally from the previous one — tell a story, don't list specs.
  Explain "why they did it this way, and what that buys you."
- Open with a hook: "This team starts from the question ...", "The interesting part is ..."
- Numbers always come with context: add one clause on why the number matters.
- Addressing the reader is fine: "Worth a look if you work on ..."

## Zotero adapter (optional)

Off by default. Connect once with `python3 scripts/zotero_setup.py` (or ask Hermes to
"connect my Zotero") — it stores a **read-only** key in `~/.hermes/.env`. When set, the daily
run pulls a few extra candidates that match your Zotero library (privacy: titles + abstracts
are sent to OpenRouter for embedding). Tunables (env vars, all optional, sensible defaults):

- `ZOTERO_HALF_LIFE_DAYS` (default 60) — recency half-life; recently-added papers weigh more
- `ZOTERO_LOOKBACK_DAYS` (default 7) — how fresh the arXiv candidates must be
- `ZOTERO_TOPK` (default 5) — how many library candidates to supply per run
- `ZOTERO_COLLECTION` — restrict to one Zotero collection key (default: whole library)
- `ZOTERO_ARXIV_CATEGORIES` (default `cs.CL,cs.LG,cs.AI,cs.CV,stat.ML`) — recent papers are
  pulled broadly from these arXiv categories, then ranked by library similarity (embeddings do
  the filtering, so no keyword tuning needed)
- `ZOTERO_MAX_LIBRARY_ITEMS` (default 400) / `ZOTERO_CANDIDATE_CAP` (default 200) — safety caps
- `ZOTERO_MIN_SCORE` (default 0.40) — drop candidates below this library-similarity score
  (observed: relevant papers ≈0.5+, unrelated ≈0.3)
