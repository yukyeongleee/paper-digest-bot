#!/usr/bin/env python3
"""Zotero 소스 어댑터 — 라이브러리 연관 최신 arXiv 논문을 '추가 후보'로 공급한다.

파이프라인에 소스 하나를 더하는 것뿐이다. 선정·중복제거·발송·리액션 로직은 건드리지 않는다.
stdout에 후보 JSON 배열을 출력한다(빈 배열 가능). 하드 실패 시 `[]`를 찍고 exit!=0 —
호출자(에이전트)는 exit 0 + 유효 JSON일 때만 사용하고, 아니면 무시하고 다른 소스로 진행한다.

    python3 scripts/zotero_source.py

동작: Zotero 라이브러리 fetch → 임베딩(신규만 캐시) → 최근성 가중(반감기 기본 60일)
     → interests/라이브러리 기반 arXiv 최근 후보 → top-3 최대유사도 점수 → 상위 K편.
비밀키는 env / ~/.hermes/.env 에서 읽기만 한다 (절대 쓰지 않음).
"""

import json
import math
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CACHE_PATH = PROJECT_ROOT / "state" / "zotero-embeddings.json"
SENT_PATH = PROJECT_ROOT / "state" / "sent-papers.jsonl"
INTERESTS_PATH = PROJECT_ROOT / "profile" / "interests.md"

ZOTERO_API = "https://api.zotero.org"
ARXIV_API = "https://export.arxiv.org/api/query"
OPENROUTER_EMBED = "https://openrouter.ai/api/v1/embeddings"

# --- 튜너블 (env로 오버라이드 가능) ---
EMBED_MODEL = "openai/text-embedding-3-small"
EMBED_DIMS = 1536
PREPROC_ID = 1                 # 텍스트 전처리 방식 버전 (바뀌면 캐시 무효화)
CACHE_SCHEMA = 1
EMBED_CHAR_CAP = 8000          # 항목당 임베딩 입력 문자 상한
EMBED_BATCH_ITEMS = 64
EMBED_BATCH_CHARS = 90000
ARXIV_DELAY_S = 3.0            # arXiv 요청 간 대기 (API 예절)
ARXIV_MAX_RESULTS = 50
MAX_ARXIV_QUERIES = 3
WANTED_TYPES = {"journalArticle", "conferencePaper", "preprint", "report", "thesis"}
ARXIV_ID_RE = re.compile(r"\b(\d{4}\.\d{4,5})(v\d+)?\b")
ATOM = "{http://www.w3.org/2005/Atom}"


def eprint(*a):
    print(*a, file=sys.stderr)


def env(name, default=None):
    v = os.environ.get(name)
    if v and v.strip():
        return v.strip()
    envf = Path(os.environ.get("HERMES_HOME", Path.home() / ".hermes")) / ".env"
    if envf.exists():
        try:
            for line in envf.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if line.startswith(name + "="):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
        except OSError:
            pass
    return default


def env_int(name, default):
    try:
        return int(env(name, str(default)))
    except (TypeError, ValueError):
        return default


class HardFail(Exception):
    """어댑터 전체를 [] 로 종료시키는 실패 (Zotero 인증·임베딩 서비스 등)."""


# ---------------- HTTP ----------------

def _http(req, timeout=30, retries=3):
    """urlopen + 429/5xx 백오프. Retry-After/Backoff 헤더 존중."""
    for attempt in range(retries + 1):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.status, dict(resp.headers), resp.read()
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                wait = e.headers.get("Retry-After") or e.headers.get("Backoff") or 3
                try:
                    wait = float(wait)
                except (TypeError, ValueError):
                    wait = 3.0
                eprint(f"warn: HTTP {e.code}, retry in {wait}s")
                time.sleep(min(wait, 15))
                continue
            raise
    raise HardFail("unreachable")


def zotero_get(path, key, params=None):
    q = ("?" + urllib.parse.urlencode(params)) if params else ""
    req = urllib.request.Request(
        f"{ZOTERO_API}{path}{q}",
        headers={"Zotero-API-Version": "3", "Zotero-API-Key": key},
    )
    try:
        return _http(req)
    except urllib.error.HTTPError as e:
        raise HardFail(f"Zotero API error {e.code} — check ZOTERO_API_KEY (read access) and ZOTERO_USER_ID")


# ---------------- Zotero library ----------------

def extract_arxiv_id(data):
    for field in ("archiveID", "url", "DOI", "extra"):
        val = str(data.get(field, "") or "")
        m = ARXIV_ID_RE.search(val)
        if m:
            return m.group(1)
    return None


def fetch_library(key, user_id, collection=None, cap=400):
    """최상위 항목을 dateAdded 내림차순으로 페이지네이션. 초록 있는 논문형만."""
    base = f"/users/{user_id}/items/top"
    if collection:
        base = f"/users/{user_id}/collections/{collection}/items/top"
    items, seen_keys = [], set()
    start = 0
    while True:
        _, hdrs, body = zotero_get(
            base, key,
            params={"limit": 100, "start": start, "sort": "dateAdded", "direction": "desc"},
        )
        try:
            page = json.loads(body)
        except json.JSONDecodeError:
            raise HardFail("Zotero response was not valid JSON")
        if not page:
            break
        for it in page:
            ikey = it.get("key")
            ver = it.get("version")
            d = it.get("data", {}) or {}
            if not ikey or ikey in seen_keys:
                continue
            seen_keys.add(ikey)
            if d.get("itemType") not in WANTED_TYPES:
                continue
            title = (d.get("title") or "").strip()
            abstract = (d.get("abstractNote") or "").strip()
            if not title or not abstract:
                continue
            items.append({
                "key": ikey, "version": ver, "title": title, "abstract": abstract,
                "dateAdded": d.get("dateAdded", ""), "arxiv_id": extract_arxiv_id(d),
            })
            if len(items) >= cap:
                return items
        if len(page) < 100:
            break
        start += 100
        time.sleep(0.2)
    return items


def recency_weight(date_added, half_life_days):
    try:
        added = datetime.strptime(date_added, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        age = (datetime.now(timezone.utc) - added).days
    except (ValueError, TypeError):
        age = 365
    return 0.5 ** (max(0, age) / half_life_days)


# ---------------- Embeddings (OpenRouter) ----------------

def _preproc(text):
    return re.sub(r"\s+", " ", text).strip()[:EMBED_CHAR_CAP]


def _normalize(vec):
    n = math.sqrt(sum(x * x for x in vec))
    if not math.isfinite(n) or n == 0.0:
        return None
    return [x / n for x in vec]


def openrouter_embed(texts, key):
    """텍스트 리스트 → 정규화 벡터 리스트. 건수+문자수로 배치, index로 재조립."""
    out = [None] * len(texts)
    batch, batch_ids, chars = [], [], 0
    order = list(range(len(texts)))

    def flush():
        nonlocal batch, batch_ids, chars
        if not batch:
            return
        payload = json.dumps({"model": EMBED_MODEL, "input": batch, "dimensions": EMBED_DIMS}).encode()
        req = urllib.request.Request(
            OPENROUTER_EMBED, data=payload,
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
        )
        _, _, body = _http(req, timeout=60)
        try:
            data = json.loads(body).get("data", [])
        except json.JSONDecodeError:
            raise HardFail("embedding response was not valid JSON")
        if len(data) != len(batch):
            raise HardFail(f"embedding count mismatch: got {len(data)} for {len(batch)}")
        for d in data:
            idx = d.get("index")
            vec = d.get("embedding")
            if idx is None or not isinstance(vec, list) or len(vec) != EMBED_DIMS:
                raise HardFail("embedding item malformed")
            nv = _normalize(vec)
            if nv is None:
                raise HardFail("embedding had zero/NaN norm")
            out[batch_ids[idx]] = nv
        batch, batch_ids, chars = [], [], 0

    for gi in order:
        t = texts[gi]
        if chars + len(t) > EMBED_BATCH_CHARS and batch:
            flush()
        batch.append(t)
        batch_ids.append(gi)
        chars += len(t)
        if len(batch) >= EMBED_BATCH_ITEMS:
            flush()
    flush()
    return out


# ---------------- Embedding cache ----------------

def load_cache():
    if not CACHE_PATH.exists():
        return {}
    try:
        c = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        eprint("warn: cache corrupt — rebuilding")
        try:
            CACHE_PATH.rename(CACHE_PATH.with_suffix(".json.bad"))
        except OSError:
            pass
        return {}
    if (c.get("schema") != CACHE_SCHEMA or c.get("model") != EMBED_MODEL
            or c.get("dimensions") != EMBED_DIMS or c.get("preproc") != PREPROC_ID):
        eprint("warn: cache namespace changed — rebuilding")
        return {}
    return c.get("items", {})


def save_cache(items):
    payload = {
        "schema": CACHE_SCHEMA, "model": EMBED_MODEL,
        "dimensions": EMBED_DIMS, "preproc": PREPROC_ID, "items": items,
    }
    CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp = CACHE_PATH.parent / (CACHE_PATH.name + ".tmp")
    tmp.write_text(json.dumps(payload), encoding="utf-8")
    os.replace(tmp, CACHE_PATH)


def library_vectors(lib, key):
    """캐시된 임베딩 재사용, 신규/변경분만 새로 임베딩. 현재 라이브러리에 없는 항목은 prune."""
    cached = load_cache()
    to_embed, to_embed_keys = [], []
    for it in lib:
        c = cached.get(it["key"])
        if not c or c.get("version") != it["version"]:
            to_embed.append(_preproc(f"{it['title']}\n{it['abstract']}"))
            to_embed_keys.append(it["key"])
    if to_embed:
        eprint(f"info: embedding {len(to_embed)} new/changed library item(s)")
        vecs = openrouter_embed(to_embed, key)
        by_key = {it["key"]: it["version"] for it in lib}
        for k, v in zip(to_embed_keys, vecs):
            cached[k] = {"version": by_key[k], "vec": v}
    live = {it["key"] for it in lib}
    pruned = {k: cached[k] for k in cached if k in live}
    save_cache(pruned)
    return [pruned[it["key"]]["vec"] for it in lib]


# ---------------- Candidate pool (arXiv) ----------------

def load_interest_keywords():
    if not INTERESTS_PATH.exists():
        return []
    out, skip = [], False
    for line in INTERESTS_PATH.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if s.startswith("#"):
            low = s.lower()
            skip = any(t in s for t in ("낮은 관심",)) or any(
                t in low for t in ("low interest", "low-interest", "이력", "history", "feedback", "반영"))
            continue
        if skip:
            continue
        if s.startswith("- ") or s.startswith("* "):
            kw = s[2:].replace("**", "").strip().strip('"')
            # 영어 위주 키워드만 arXiv 검색에 유효
            if 3 <= len(kw) <= 120 and sum(c.isascii() and c.isalpha() for c in kw) >= 3:
                out.append(kw)
    return out


def build_queries(interest_kws, recent_titles):
    phrases = list(interest_kws)
    if len(phrases) < 3:
        for t in recent_titles[:4]:
            short = " ".join(t.split()[:6])
            if short:
                phrases.append(short)
    phrases = phrases[:9]
    queries = []
    for i in range(0, len(phrases), 3):
        chunk = phrases[i:i + 3]
        queries.append(" OR ".join(f'all:"{p}"' for p in chunk))
        if len(queries) >= MAX_ARXIV_QUERIES:
            break
    return queries


def parse_atom(body):
    root = ET.fromstring(body)
    papers = []
    for e in root.findall(f"{ATOM}entry"):
        id_el = e.find(f"{ATOM}id")
        id_text = (id_el.text or "") if id_el is not None else ""
        if "/abs/" not in id_text:  # 에러 엔트리 등 스킵
            continue
        raw = id_text.split("/abs/")[-1]
        aid = re.sub(r"v\d+$", "", raw).strip()
        title = re.sub(r"\s+", " ", (e.findtext(f"{ATOM}title") or "")).strip()
        summary = re.sub(r"\s+", " ", (e.findtext(f"{ATOM}summary") or "")).strip()
        published = (e.findtext(f"{ATOM}published") or "").strip()
        authors = [a.findtext(f"{ATOM}name") or "" for a in e.findall(f"{ATOM}author")]
        authors = [a for a in authors if a]
        auth_str = ", ".join(authors[:4]) + (" 외" if len(authors) > 4 else "")
        if not aid or not title or not summary:
            continue
        papers.append({
            "arxiv_id": aid, "title": title, "abstract": summary,
            "authors": auth_str, "published": published[:10],
            "published_dt": published, "url": f"https://arxiv.org/abs/{aid}",
        })
    return papers


def fetch_candidates(queries, lookback_days, exclude, cap):
    cutoff = datetime.now(timezone.utc).timestamp() - lookback_days * 86400
    pool, seen = {}, set()
    for qi, q in enumerate(queries):
        if qi > 0:
            time.sleep(ARXIV_DELAY_S)
        params = urllib.parse.urlencode({
            "search_query": q, "start": 0, "max_results": ARXIV_MAX_RESULTS,
            "sortBy": "submittedDate", "sortOrder": "descending",
        })
        try:
            _, _, body = _http(urllib.request.Request(f"{ARXIV_API}?{params}"), timeout=45)
            for p in parse_atom(body):
                aid = p["arxiv_id"]
                if aid in seen or aid in exclude:
                    continue
                try:
                    dt = datetime.fromisoformat(p["published_dt"].replace("Z", "+00:00"))
                    if dt.timestamp() < cutoff:
                        continue
                except ValueError:
                    pass  # 날짜 파싱 실패해도 후보로 유지
                seen.add(aid)
                pool[aid] = p
                if len(pool) >= cap:
                    return list(pool.values())
        except Exception as e:  # noqa: BLE001 — 쿼리 하나 실패는 나머지에 영향 없음
            eprint(f"warn: arXiv query {qi} failed, skipping: {e}")
    return list(pool.values())


def load_sent_ids():
    ids = set()
    if not SENT_PATH.exists():
        return ids
    for line in SENT_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            aid = json.loads(line).get("arxiv_id", "")
            if aid:
                ids.add(re.sub(r"v\d+$", "", str(aid)))
        except json.JSONDecodeError:
            continue
    return ids


# ---------------- Scoring ----------------

def score(cand_vecs, lib_vecs, weights, lib_titles, min_score):
    m = min(3, len(lib_vecs))
    results = []
    for i, cv in enumerate(cand_vecs):
        if cv is None:
            results.append((0.0, None))
            continue
        sims = [sum(a * b for a, b in zip(cv, lv)) for lv in lib_vecs]
        eff = [max(0.0, s) * w for s, w in zip(sims, weights)]
        top = sorted(eff, reverse=True)[:m]
        sc = sum(top) / m if m else 0.0
        nearest = max(range(len(sims)), key=lambda j: sims[j]) if sims else None
        results.append((sc, lib_titles[nearest] if nearest is not None else None))
    _ = min_score  # applied by caller
    return results


# ---------------- main ----------------

def run():
    zkey = env("ZOTERO_API_KEY")
    zuid = env("ZOTERO_USER_ID")
    okey = env("OPENROUTER_API_KEY")
    if not zkey or not zuid:
        eprint("Zotero not configured (optional) — no library candidates.")
        print("[]")
        return 0  # 미설정은 실패가 아님
    if not okey:
        raise HardFail("OPENROUTER_API_KEY missing — cannot embed")

    half_life = env_int("ZOTERO_HALF_LIFE_DAYS", 60)
    lookback = env_int("ZOTERO_LOOKBACK_DAYS", 7)
    topk = env_int("ZOTERO_TOPK", 5)
    max_lib = env_int("ZOTERO_MAX_LIBRARY_ITEMS", 400)
    cand_cap = env_int("ZOTERO_CANDIDATE_CAP", 200)
    try:
        min_score = float(env("ZOTERO_MIN_SCORE", "0.0"))
    except ValueError:
        min_score = 0.0
    collection = env("ZOTERO_COLLECTION")

    lib = fetch_library(zkey, zuid, collection=collection, cap=max_lib)
    if not lib:
        eprint("Zotero library has no top-level items with abstracts.")
        print("[]")
        return 0
    eprint(f"info: {len(lib)} library items")

    lib_vecs = library_vectors(lib, okey)
    weights = [recency_weight(it["dateAdded"], half_life) for it in lib]
    lib_titles = [it["title"] for it in lib]
    lib_ids = {it["arxiv_id"] for it in lib if it["arxiv_id"]}

    interest_kws = load_interest_keywords()
    recent_titles = [it["title"] for it in lib[:8]]  # dateAdded desc → 최신
    queries = build_queries(interest_kws, recent_titles)
    if not queries:
        eprint("no usable interest/library queries — nothing to search.")
        print("[]")
        return 0

    exclude = lib_ids | load_sent_ids()
    cands = fetch_candidates(queries, lookback, exclude, cand_cap)
    if not cands:
        eprint("no fresh arXiv candidates in window.")
        print("[]")
        return 0
    eprint(f"info: {len(cands)} candidate(s) after dedup")

    cand_vecs = openrouter_embed([_preproc(f"{c['title']}\n{c['abstract']}") for c in cands], okey)
    scored = score(cand_vecs, lib_vecs, weights, lib_titles, min_score)

    ranked = []
    for c, (sc, nearest) in zip(cands, scored):
        if sc < min_score:
            continue
        ranked.append({
            "arxiv_id": c["arxiv_id"], "title": c["title"], "abstract": c["abstract"],
            "authors": c["authors"], "published": c["published"], "url": c["url"],
            "lib_score": round(sc, 4), "nearest_lib": nearest,
        })
    ranked.sort(key=lambda r: r["lib_score"], reverse=True)
    print(json.dumps(ranked[:topk], ensure_ascii=False))
    eprint(f"info: returned {min(len(ranked), topk)} candidate(s)")
    return 0


def main():
    try:
        return run()
    except HardFail as e:
        eprint(f"error: {e}")
        print("[]")
        return 1
    except Exception as e:  # noqa: BLE001 — 다이제스트를 막지 않도록 무엇이든 흡수
        eprint(f"error: unexpected: {e}")
        print("[]")
        return 1


if __name__ == "__main__":
    sys.exit(main())
