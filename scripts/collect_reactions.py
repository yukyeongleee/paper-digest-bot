#!/usr/bin/env python3
"""최근 보낸 다이제스트 메시지들의 Slack 리액션을 수집한다.

- state/sent-papers.jsonl 에서 최근 N일 메시지를 읽고
- Slack API reactions.get 으로 현재 리액션 상태를 조회해
- state/feedback.jsonl 에 한 줄씩 append, 요약을 stdout에 출력한다.

feedback.jsonl은 실행마다 스냅샷을 append한다 (같은 논문이 여러 줄) —
소비자는 arxiv_id별 최신 항목 기준으로 판단할 것.
토큰은 SLACK_BOT_TOKEN 환경변수, 없으면 ~/.hermes/.env 에서 읽는다.
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SENT_FILE = PROJECT_ROOT / "state" / "sent-papers.jsonl"
FEEDBACK_FILE = PROJECT_ROOT / "state" / "feedback.jsonl"
LOOKBACK_DAYS = 7

# 리액션 → 피드백 가중치 (요약 출력용; 해석 규칙의 원본은 AGENTS.md)
WEIGHTS = {
    # 강한 관심 (+2)
    "heart": 2, "fire": 2, "star-struck": 2, "100": 2, "heavy_plus_sign": 2,
    # 관심 (+1)
    "+1": 1, "thumbsup": 1, "clap": 1, "raised_hands": 1, "star": 1,
    # 읽어볼 것/보관 (+1, 주간 top 후보 가점)
    "eyes": 1, "bookmark": 1,
    # 지루함/관심 없음 (-1)
    "-1": -1, "thumbsdown": -1, "sleeping": -1, "yawning_face": -1,
    # 이 주제 그만 (-2)
    "x": -2, "no_entry_sign": -2, "heavy_minus_sign": -2,
}


def load_token() -> str:
    token = os.environ.get("SLACK_BOT_TOKEN", "").strip()
    if token:
        return token
    env_file = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes")) / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            line = line.strip()
            if line.startswith("SLACK_BOT_TOKEN="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    sys.exit("error: SLACK_BOT_TOKEN not found (env or ~/.hermes/.env)")


def slack_get(method: str, token: str, params: dict) -> dict:
    url = f"https://slack.com/api/{method}?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 3:
                delay = max(1, int(e.headers.get("Retry-After") or 5))
                print(f"warn: HTTP 429, retry in {delay}s", file=sys.stderr)
                time.sleep(delay)
                continue
            raise
    raise RuntimeError("unreachable")


def load_recent_entries() -> list[dict]:
    """최근 N일 발송 기록. 깨진 줄/필드 누락은 경고 후 건너뛴다."""
    cutoff = datetime.now(timezone.utc).date() - timedelta(days=LOOKBACK_DAYS)
    entries = []
    for lineno, line in enumerate(SENT_FILE.read_text().splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        try:
            e = json.loads(line)
            sent_date = datetime.strptime(e["date"], "%Y-%m-%d").date()
            _ = e["channel"], e["ts"], e["arxiv_id"]  # 필수 필드 검증
        except (json.JSONDecodeError, KeyError, ValueError, TypeError) as exc:
            print(f"warn: skipping bad line {lineno} in sent-papers.jsonl: {exc}", file=sys.stderr)
            continue
        if sent_date >= cutoff:  # 날짜(로컬 달력일) 기준 비교 — 타임존 스큐 회피
            entries.append(e)
    return entries


def main() -> None:
    token = load_token()
    if not SENT_FILE.exists():
        print("no sent-papers.jsonl yet — nothing to collect")
        return

    entries = load_recent_entries()
    if not entries:
        print(f"no messages in the last {LOOKBACK_DAYS} days")
        return

    fetched_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    results = []
    with FEEDBACK_FILE.open("a") as out:
        for e in entries:
            try:
                resp = slack_get(
                    "reactions.get",
                    token,
                    {"channel": e["channel"], "timestamp": e["ts"], "full": "true"},
                )
            except Exception as exc:
                print(f"warn: reactions.get error for {e['arxiv_id']}: {exc}", file=sys.stderr)
                continue
            if not resp.get("ok"):
                print(f"warn: reactions.get failed for {e['arxiv_id']}: {resp.get('error')}", file=sys.stderr)
                continue
            reactions = {
                r["name"]: r["count"]
                for r in resp.get("message", {}).get("reactions", [])
            }
            record = {
                "fetched_at": fetched_at,
                "arxiv_id": e["arxiv_id"],
                "title": e.get("title", ""),
                "interest_group": e.get("interest_group", ""),
                "reactions": reactions,
            }
            out.write(json.dumps(record, ensure_ascii=False) + "\n")
            results.append(record)
            time.sleep(1)  # tier-3 rate limit 여유

    print(f"collected reactions for {len(results)} message(s):")
    for r in results:
        score = sum(WEIGHTS.get(n, 0) * c for n, c in r["reactions"].items())
        signal = f"{score:+d}" if r["reactions"] else "(none)"
        print(f"  [{r['interest_group']}] {r['arxiv_id']} {r['title'][:50]}: {signal} {r['reactions']}")


if __name__ == "__main__":
    main()
