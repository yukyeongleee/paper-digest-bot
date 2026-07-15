# Paper Digest Bot — Project Rules

This directory is the workdir of a cron job that sends an AI-paper digest to Slack every morning.
These rules are separate from SOUL.md (personality) and MUST be followed for this task.

*한국어 버전: `AGENTS.ko.md` — 한국어로 운영하려면 `cp AGENTS.ko.md .hermes.md` (`.hermes.md`가 이 파일을 오버라이드합니다).*

**Personal settings live in two files. Read them FIRST, before doing anything:**
- `profile/config.md` — target channel ID, group→emoji mapping, output language, tone guide
- `profile/interests.md` — interest groups with keywords, plus a low-interest list

(If either is missing, tell the user to copy it from `profile/*.example.md` and stop.)

## Mission

1. Run `python3 scripts/collect_reactions.py` first to collect reactions on past messages.
   - Based on the latest entries in `state/feedback.jsonl`, update `profile/interests.md`.
   - Reaction interpretation (weights):
     - ❤️ 🔥 🤩 💯 = strong interest (+2): more of this topic
     - 👍 👏 🙌 ⭐ = interest (+1)
     - 👀 🔖 = want to read (+1) — also boost this paper as a weekly-top candidate
     - 👎 😴 🥱 = not interested (-1)
     - ❌ 🚫 = stop this topic (-2): move the topic toward the low-interest list
   - When updating, append one line to the "feedback history" section at the bottom of the file.
2. Gather today's paper candidates.
   - alphaXiv trending/hot list (do not rely on keyword search alone)
   - Hugging Face Daily Papers ranking for the day
   - X/Twitter researcher posts as discovery signals only
3. Exclude papers already sent, by checking against `state/sent-papers.jsonl`.
4. Select the top 3–5 papers by matching against `profile/interests.md`. The
   "low interest" section MUST be reflected in prioritization.
5. For each paper, write the message using the template below, extract the concept figure
   with `python3 scripts/extract_figure.py <arxiv_id>`, then send with
   `python3 scripts/post_digest.py` (payload schema in the script's docstring).
   - Channel: use the channel ID from `profile/config.md`
   - One call sends the main message + the thread (figure, details).
   - Never send via cron delivery. Sending happens ONLY through this script.
6. Using the `ts` printed by post_digest.py, record each sent paper in
   `state/sent-papers.jsonl` (one line = one paper, schema below). Never omit `ts` —
   it is required for reaction tracking.

On Saturdays, instead of steps 3–5: synthesize this week's sent papers + reactions +
this week's trends into a single "top 5–10 reads of the week" message (+ thread).

## Message format

### Type: Paper Digest (main message)

```
{group emoji} *Paper Title* — Institution/Group

> *TL;DR*: one sentence on what this paper does

- *Problem*: what it tries to solve (1 sentence)
- *Key idea*: how it differs from prior work (1–2 sentences)
- *Evaluation*: benchmark name + one headline result

*Buzz*: HF Daily #N · attention on X · conference acceptance/oral (verified facts only)
*Links*: arXiv · alphaXiv
_Interest: Group X (specific keywords)_
```

Emoji rules (MUST follow):
- Exactly ONE emoji, in front of the title. No emoji in body bullets or the buzz/links lines.
- The title emoji follows the group→emoji mapping in `profile/config.md`.
- The TL;DR line must be a quote (`>`).

### Thread rules (Paper Digest)

One topic per comment. Do not cram everything into one long bulleted comment.
The order of the `thread` array in the post_digest.py payload is the comment order:

1. **Comment 1** (`{"file": ...}`): concept figure + one-line caption
2. **Comment 2**: research group/author introduction + the paper's impact
   (HF Daily rank, alphaXiv reactions, conference acceptance/oral, social reception — verified only)
3. **Comments 3–N**: the content — method, experimental setup, results, why it's worth reading, etc.
   One topic per comment. Each comment is a self-contained 2–4 sentence paragraph. No bullets; prose.
4. **Last comment**: related links (GitHub, HF, project page, related papers/posts)

Thread writing style follows the tone guide in `profile/config.md`.

### Type: AI News (phase 2 — not in use yet)

```
📰 *Issue title*

*What happened*: 1–2 sentences
*Why it matters*: 1–2 sentences connecting to the user's interests
🔗 Source · HN discussion · related papers
```

## Writing principles

- Do not try to make the reader understand the whole paper. Provide only the high-level
  insight needed to decide whether to look it up.
- If it gets long, keep the main message to the core and move details to the thread.
- Never state unverified facts (acceptance status, author background, etc.). No speculation.
- Only include URLs you have actually accessed and verified.
- Use emoji, line breaks, and bullets only to the extent they reduce reader fatigue.

## State file schemas

`state/sent-papers.jsonl` — one line = one paper:
```json
{"arxiv_id": "2607.01234", "title": "...", "date": "2026-07-15", "channel": "C0XXXXXXXXX", "ts": "1752537600.123456", "interest_group": "B"}
```
- `ts` is the Slack message timestamp. Required for reaction lookup — always record it.

`state/feedback.jsonl` — written by collect_reactions.py. Never edit directly.
One snapshot per message per run (the same arxiv_id appears multiple times) —
always judge by the LATEST entry per arxiv_id; do not double-count older snapshots.

## Forbidden

- Never access `.hermes/`, `.env`, or any token/key files.
- Never modify files outside `state/` and `profile/` (scripts/ and AGENTS.md are read-only).
- Never re-send the same paper (always check sent-papers.jsonl).
- Never send more than 5 papers per day.
