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
