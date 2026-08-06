#!/usr/bin/env python3
"""Zotero 연결 헬퍼 — 사람이 1회 직접 실행한다 (cron/에이전트 런타임 아님).

API 키 하나만 붙여넣으면 userID를 자동으로 알아내 검증하고,
`~/.hermes/.env`에 ZOTERO_API_KEY / ZOTERO_USER_ID 를 기록한다.

    python3 scripts/zotero_setup.py

이 스크립트는 `.env`에 쓰는 유일한 경로다 — 다이제스트 cron/에이전트는 env만 읽고
절대 `.env`를 수정하지 않는다. Zotero 연동은 완전 선택 기능이다.
"""

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ZOTERO_API = "https://api.zotero.org"
KEY_PAGE = "https://www.zotero.org/settings/keys/new"
ENV_PATH = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes")) / ".env"


def _get(url: str, key: str | None = None, timeout: int = 30):
    headers = {"Zotero-API-Version": "3"}
    if key:
        headers["Zotero-API-Key"] = key  # 키는 헤더로 (쿼리 파라미터 금지)
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.status, resp.headers, resp.read()


def write_env(key: str, user_id: str) -> str:
    """.env에 두 키를 append(있으면 스킵). 원자적 교체 + 권한 0600."""
    ENV_PATH.parent.mkdir(parents=True, exist_ok=True)
    existing = ENV_PATH.read_text(encoding="utf-8") if ENV_PATH.exists() else ""
    present = {
        "ZOTERO_API_KEY": any(l.strip().startswith("ZOTERO_API_KEY=") for l in existing.splitlines()),
        "ZOTERO_USER_ID": any(l.strip().startswith("ZOTERO_USER_ID=") for l in existing.splitlines()),
    }
    add = []
    if not present["ZOTERO_API_KEY"]:
        add.append(f"ZOTERO_API_KEY={key}")
    if not present["ZOTERO_USER_ID"]:
        add.append(f"ZOTERO_USER_ID={user_id}")
    if not add:
        return "unchanged"
    new = existing.rstrip("\n") + ("\n" if existing.strip() else "") + "\n".join(add) + "\n"
    tmp = ENV_PATH.parent / ".env.zotero.tmp"
    tmp.write_text(new, encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, ENV_PATH)
    return "written"


def main() -> int:
    print("Zotero 연결 (선택 기능) — 논문 추천을 당신 라이브러리에 맞춥니다.")
    print("주의: 라이브러리의 제목·초록이 임베딩을 위해 OpenRouter로 전송됩니다. 읽기 전용 키를 쓰세요.\n")
    print(f"  1) 이 링크에서 API 키를 만드세요 (읽기 권한이 기본 — 그냥 Save):\n     {KEY_PAGE}")
    try:
        key = input("  2) 생성된 API 키를 붙여넣고 Enter: ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\n취소되었습니다.")
        return 1
    if not key:
        print("키가 비어 있습니다.")
        return 1

    # 키 검증 + userID 자동 획득
    try:
        _, _, body = _get(f"{ZOTERO_API}/keys/{urllib.parse.quote(key, safe='')}")
    except urllib.error.HTTPError as e:
        print(f"키 검증 실패 (HTTP {e.code}). 키를 다시 확인하세요.")
        return 1
    except Exception as e:  # noqa: BLE001
        print(f"네트워크 오류: {e}")
        return 1
    try:
        info = json.loads(body)
    except json.JSONDecodeError:
        print("Zotero 응답을 해석하지 못했습니다.")
        return 1
    user_id = info.get("userID")
    if not user_id:
        print("이 키에서 userID를 얻지 못했습니다 (라이브러리 접근 권한이 있는 키인지 확인).")
        return 1

    # 라이브러리 접근 + 편수 확인
    try:
        _, hdrs, _ = _get(f"{ZOTERO_API}/users/{user_id}/items/top?limit=1", key=key)
    except urllib.error.HTTPError as e:
        print(f"라이브러리 접근 실패 (HTTP {e.code}). 키에 읽기 권한이 있는지 확인하세요.")
        return 1
    except Exception as e:  # noqa: BLE001
        print(f"네트워크 오류: {e}")
        return 1
    total = hdrs.get("Total-Results", "?")
    username = info.get("username") or str(user_id)
    print(f"\n✓ 연결 확인 — user '{username}', 라이브러리 최상위 논문 약 {total}편")

    result = write_env(key, str(user_id))
    if result == "unchanged":
        print("이미 ZOTERO 키가 .env에 있어 변경하지 않았습니다.")
    else:
        print(f"✓ {ENV_PATH} 에 ZOTERO_API_KEY / ZOTERO_USER_ID 를 저장했습니다.")
    print("이제 다이제스트가 Zotero를 추가 소스로 사용합니다. 되돌리려면 그 두 줄을 지우세요.")
    print("테스트: python3 scripts/zotero_source.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
