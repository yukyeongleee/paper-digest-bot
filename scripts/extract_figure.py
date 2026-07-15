#!/usr/bin/env python3
"""arXiv 논문의 컨셉 피규어(첫 번째 figure)를 추출해 저장한다.

usage: python3 scripts/extract_figure.py 2607.01234
성공 시 저장된 이미지의 절대 경로를 stdout에 출력한다 (Slack 첨부용).

arXiv 네이티브 HTML → ar5iv 순으로 시도. 둘 다 실패하면 exit 1.
보안: 이미지 URL은 http(s) + arxiv.org 도메인만 허용한다 — 논문 HTML은
저자가 통제하는 콘텐츠라 file:// 등 임의 URL이 들어올 수 있다.
"""

import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
FIG_DIR = PROJECT_ROOT / "state" / "figures"

UA = {"User-Agent": "Mozilla/5.0 (paper-digest-bot; figure extraction)"}
MAX_BYTES = 25 * 1024 * 1024  # HTML/이미지 응답 크기 상한
# 신형(2607.01234v2) + 구형(cs/0701001) arXiv id
ARXIV_ID_RE = re.compile(r"^(\d{4}\.\d{4,5}(v\d+)?|[a-z][a-z-]*(\.[A-Z]{2})?/\d{7}(v\d+)?)$")


def allowed(url: str) -> bool:
    p = urllib.parse.urlparse(url)
    host = (p.hostname or "").lower()
    return p.scheme in ("http", "https") and (host == "arxiv.org" or host.endswith(".arxiv.org"))


def fetch(url: str) -> tuple[bytes, str]:
    """(내용, 리다이렉트 반영된 최종 URL) 반환. 허용 도메인 + 크기 상한 강제."""
    if not allowed(url):
        raise ValueError(f"disallowed URL: {url}")
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as resp:
        final_url = resp.geturl()
        if not allowed(final_url):  # 리다이렉트로 도메인 이탈 방지
            raise ValueError(f"redirect to disallowed URL: {final_url}")
        data = resp.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise ValueError(f"response exceeds {MAX_BYTES} bytes: {url}")
        return data, final_url


def first_figure_src(html: str) -> str | None:
    for block in re.findall(r"<figure\b.*?</figure>", html, re.S | re.I):
        m = re.search(r"""<img[^>]+src=["']([^"']+)["']""", block, re.I)
        if m:
            return m.group(1)
    return None


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("usage: extract_figure.py <arxiv_id>")
    arxiv_id = sys.argv[1].strip()
    if not ARXIV_ID_RE.match(arxiv_id):
        sys.exit(f"error: invalid arxiv id: {arxiv_id}")

    bases = [
        f"https://arxiv.org/html/{arxiv_id}",
        f"https://ar5iv.labs.arxiv.org/html/{arxiv_id}",
    ]
    for base in bases:
        try:
            raw, final_url = fetch(base)
            html = raw.decode("utf-8", errors="replace")
        except Exception as exc:
            print(f"warn: fetch failed {base}: {exc}", file=sys.stderr)
            continue
        src = first_figure_src(html)
        if not src:
            print(f"warn: no <figure> img in {base}", file=sys.stderr)
            continue
        base_tag = re.search(r"""<base[^>]+href=["']([^"']+)["']""", html, re.I)
        join_base = urllib.parse.urljoin(final_url, base_tag.group(1)) if base_tag else final_url
        img_url = urllib.parse.urljoin(join_base, src)
        try:
            data, _ = fetch(img_url)
        except Exception as exc:
            print(f"warn: image fetch failed {img_url}: {exc}", file=sys.stderr)
            continue
        ext = Path(img_url.split("?")[0]).suffix or ".png"
        FIG_DIR.mkdir(parents=True, exist_ok=True)
        out = FIG_DIR / f"{arxiv_id.replace('/', '_')}{ext}"
        out.write_bytes(data)
        print(out.resolve())
        return

    sys.exit(f"error: could not extract figure for {arxiv_id}")


if __name__ == "__main__":
    main()
