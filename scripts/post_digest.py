#!/usr/bin/env python3
"""다이제스트 메시지 1건을 Slack에 발송한다 (본문 + 스레드).

usage: python3 scripts/post_digest.py < payload.json
payload 스키마:
{
  "channel": "C0BH7MJ7CR1",
  "text": "본문 메시지 (mrkdwn)",
  "thread": [
    {"file": "/abs/path/fig.png", "caption": "컨셉 피규어 캡션"},
    {"text": "디테일 댓글 (mrkdwn)"}
  ]
}

본문 발송이 성공하면 즉시 {"ok": true, "channel": ..., "ts": ...} 를 stdout에 출력한다
— 이후 스레드 댓글이 실패해도 ts는 반드시 기록할 것 (중복 방지·리액션 추적용).
스레드 항목 실패는 stderr 경고 후 계속 진행하며, 하나라도 실패하면 exit code 2.
"""

import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path


def mrkdwn(text: str) -> str:
    """Slack mrkdwn엔 마크다운 리스트 문법이 없다 — 행머리 '- '를 실제 불릿 '• '로 변환."""
    return re.sub(r"(?m)^(\s*)[-*]\s+", r"\1• ", text)


def load_token() -> str:
    token = os.environ.get("SLACK_BOT_TOKEN", "").strip()
    if token:
        return token
    env_file = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes")) / ".env"
    if env_file.exists():
        for line in env_file.read_text().splitlines():
            if line.strip().startswith("SLACK_BOT_TOKEN="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    sys.exit("error: SLACK_BOT_TOKEN not found")


def _request(req: urllib.request.Request, timeout: int = 30) -> bytes:
    """urlopen + 429 Retry-After 재시도 (최대 3회)."""
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.read()
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 3:
                delay = max(1, int(e.headers.get("Retry-After") or 5))
                print(f"warn: HTTP 429, retry in {delay}s", file=sys.stderr)
                time.sleep(delay)
                continue
            raise
    raise RuntimeError("unreachable")


def api(method: str, token: str, payload: dict) -> dict:
    req = urllib.request.Request(
        f"https://slack.com/api/{method}",
        data=json.dumps(payload).encode(),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json; charset=utf-8",
        },
    )
    out = json.loads(_request(req))
    if not out.get("ok"):
        raise RuntimeError(f"{method} failed: {out.get('error')}")
    return out


def upload_file(token: str, channel: str, thread_ts: str, path: str, caption: str) -> None:
    data = Path(path).read_bytes()
    fname = Path(path).name
    # 1) upload URL 발급
    q = urllib.parse.urlencode({"filename": fname, "length": len(data)})
    meta = json.loads(_request(urllib.request.Request(
        f"https://slack.com/api/files.getUploadURLExternal?{q}",
        headers={"Authorization": f"Bearer {token}"},
    )))
    if not meta.get("ok"):
        raise RuntimeError(f"getUploadURLExternal failed: {meta.get('error')}")
    # 2) 파일 바이트 업로드
    _request(urllib.request.Request(meta["upload_url"], data=data, method="POST"), timeout=120)
    # 3) 업로드 완료 + 스레드에 공유
    api(
        "files.completeUploadExternal",
        token,
        {
            "files": [{"id": meta["file_id"], "title": caption or fname}],
            "channel_id": channel,
            "thread_ts": thread_ts,
            "initial_comment": caption or "",
        },
    )
    # completeUploadExternal의 공유는 비동기 — 실제로 스레드에 붙을 때까지 대기해야
    # 후속 텍스트 댓글이 피규어를 앞지르지 않는다 (최대 30초 best-effort).
    for _ in range(30):
        q = urllib.parse.urlencode({"file": meta["file_id"]})
        info = json.loads(_request(urllib.request.Request(
            f"https://slack.com/api/files.info?{q}",
            headers={"Authorization": f"Bearer {token}"},
        )))
        if not info.get("ok"):
            print(f"warn: files.info failed: {info.get('error')}", file=sys.stderr)
            time.sleep(1)
            continue
        shares = info.get("file", {}).get("shares", {})
        if any(channel in chans for chans in shares.values()):
            return
        time.sleep(1)
    print(f"warn: file share not confirmed after 30s: {meta['file_id']}", file=sys.stderr)


def main() -> None:
    payload = json.load(sys.stdin)
    token = load_token()
    channel = payload["channel"]

    try:
        main_msg = api(
            "chat.postMessage",
            token,
            {"channel": channel, "text": mrkdwn(payload["text"]), "unfurl_links": False},
        )
    except Exception as exc:
        sys.exit(f"error: {exc}")
    ts = main_msg["ts"]
    # 본문 성공 즉시 ts 출력 — 스레드가 실패해도 호출자는 ts를 기록할 수 있어야 한다.
    print(json.dumps({"ok": True, "channel": channel, "ts": ts}), flush=True)

    failed = 0
    for item in payload.get("thread", []):
        try:
            if "file" in item:
                upload_file(token, channel, ts, item["file"], item.get("caption", ""))
            elif "text" in item:
                api(
                    "chat.postMessage",
                    token,
                    {
                        "channel": channel,
                        "text": mrkdwn(item["text"]),
                        "thread_ts": ts,
                        "unfurl_links": False,
                        "unfurl_media": False,
                    },
                )
            time.sleep(0.5)
        except Exception as exc:
            failed += 1
            print(f"warn: thread item failed: {exc}", file=sys.stderr)

    if failed:
        sys.exit(2)


if __name__ == "__main__":
    main()
