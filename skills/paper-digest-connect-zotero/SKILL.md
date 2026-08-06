---
name: paper-digest-connect-zotero
description: "Connect the user's Zotero library to the paper-digest bot (optional): take one read-only API key, verify it, and store credentials. Trigger on: connect zotero, zotero 연결, link zotero, /paper-digest-connect-zotero."
version: 1.0.0
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [zotero, connect, setup, paper-digest, paper-digest-bot, api-key, 조테로, 연결]
    related_skills: []
---

# Connect Zotero (optional)

Purpose: help the user connect their Zotero library so the paper-digest bot can add
library-relevant candidates. This is **optional** — if the user isn't interested, stop and say
they can skip it with no downside.

This runs the repo's helper `scripts/zotero_setup.py`, which is the ONLY thing that writes
credentials. Never write `~/.hermes/.env` yourself; always go through the script.

## Steps

1. **Say it's optional + the privacy note, briefly.** The bot will send the library's paper
   titles and abstracts to OpenRouter (for embeddings). Use a **read-only** Zotero key.

2. **Give the key link and ask for the key.** Tell the user:
   - Open https://www.zotero.org/settings/keys/new — the default (read-only) is fine, just Save.
   - Paste the API key back to you here.
   Wait for their reply. If they change their mind, stop.

3. **Locate the repo.** The helper lives in the paper-digest-bot workdir. If your current
   working directory already contains `scripts/zotero_setup.py`, use it directly. Otherwise ask
   the user for the paper-digest-bot directory and `cd` there first.

4. **Run the connect helper non-interactively**, piping the key the user pasted into it (this
   avoids echoing the key into argv):

   ```bash
   printf '%s\n' 'PASTE_THE_USER_KEY_HERE' | python3 scripts/zotero_setup.py
   ```

   The script validates the key, auto-derives the numeric user ID, confirms library access, and
   appends `ZOTERO_API_KEY` / `ZOTERO_USER_ID` to `~/.hermes/.env`.

5. **Report the result** to the user: on success it prints `✓ 연결 확인 — user '...', ... N편`.
   Then tell them they can verify with `python3 scripts/zotero_source.py` and that tomorrow's
   digest will start including a few library-relevant candidates. To undo, remove those two
   lines from `~/.hermes/.env`.

## Failure handling

- HTTP 403/invalid → the key is wrong or lacks library read; ask them to recreate it.
- If the helper isn't found, you're not in the paper-digest-bot workdir — resolve the path first.
- Never retry with a made-up key; only use exactly what the user pasted.
