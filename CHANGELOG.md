# Changelog

All notable changes to this project are documented here.
Format: [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) · Versioning: [SemVer](https://semver.org/)

State-file schema changes (`state/*.jsonl`, `profile/*.md` structure) are always called out
in a **Migration** subsection — check it before pulling a new version onto a running bot.

## [Unreleased]

### Added
- Exploration seeds: HF Daily / alphaXiv top-3 papers always shared (🌱), even outside
  interests — positive reactions seed new topics into the profile
- Influence-account mention bonus (accounts configurable in `profile/config.md`)
- Rankings read for the most recent completed UTC day (recommended daily cron: 09:10 KST)
- Weekly digest redesigned as one message + thread in a dedicated weekly channel:
  Type 1 (conference highlights: trends + 5 notable papers by interest×hype) or
  Type 2 (union of DAIR.AI / TuringPost weekly picks, keyword-grouped thread comments);
  re-shared papers marked 👀, no source attribution
- Influence-mentioned papers eligible regardless of arXiv/ranking recency
- Expanded reaction vocabulary with weights: ❤️🔥🤩💯 (+2), 👍👏🙌⭐ (+1),
  👀🔖 (+1, weekly-top boost), 👎😴🥱 (−1), ❌🚫 (−2)

### Fixed
- Setup docs: the Slack app additionally needs the `reactions:read` bot scope
  (not included in the Hermes-generated manifest)

## [0.1.0] - 2026-07-15

### Added
- Daily paper digest: alphaXiv + HF Daily Papers → interest-matched top 3–5 → Slack
  message with concept figure and thread-style explainer
- Weekly top 5–10 reading list (Saturdays)
- Reaction feedback loop: 👍/👎/❤️ batch-polled each run, agent updates `profile/interests.md`
- Dedup via `state/sent-papers.jsonl` (message `ts` recorded for reaction tracking)
- `scripts/post_digest.py` — posts main + thread, waits out Slack's async file share so the
  figure always lands as comment 1, returns `ts`
- `scripts/extract_figure.py` — concept figure from arXiv HTML (handles redirects and `<base href>`)
- Bilingual instruction set: `AGENTS.md` (en) / `AGENTS.ko.md` (ko, activate via `.hermes.md`),
  example config/interests/SOUL in both languages
- Personalization split: gitignored `profile/config.md`, `profile/interests.md`, `.hermes.md`
