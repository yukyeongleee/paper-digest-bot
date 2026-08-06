#!/usr/bin/env python3
"""zotero_source 어댑터의 오프라인 유닛 테스트 (stdlib only, 네트워크 없음).

    python3 -m unittest tests/test_zotero_source.py
"""
import importlib.util
import unittest
from pathlib import Path

# scripts/zotero_source.py 를 패키지 없이 로드
_SPEC = importlib.util.spec_from_file_location(
    "zotero_source", Path(__file__).resolve().parent.parent / "scripts" / "zotero_source.py"
)
zs = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(zs)


ATOM_FEED = """<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <entry>
    <id>http://arxiv.org/abs/2607.12345v2</id>
    <title>Tree-structured   code   generation</title>
    <summary>We study   AST-aligned decoding.</summary>
    <published>2026-07-20T00:00:00Z</published>
    <author><name>Alice</name></author>
    <author><name>Bob</name></author>
  </entry>
  <entry>
    <id>http://arxiv.org/api/errors#missing</id>
    <title>Error</title>
    <summary>bad</summary>
  </entry>
</feed>"""


class TestAtomParsing(unittest.TestCase):
    def test_parses_paper_and_skips_error_entry(self):
        papers = zs.parse_atom(ATOM_FEED)
        self.assertEqual(len(papers), 1)
        p = papers[0]
        self.assertEqual(p["arxiv_id"], "2607.12345")          # vN stripped
        self.assertEqual(p["title"], "Tree-structured code generation")  # whitespace collapsed
        self.assertEqual(p["authors"], "Alice, Bob")
        self.assertEqual(p["url"], "https://arxiv.org/abs/2607.12345")


class TestArxivIdExtraction(unittest.TestCase):
    def test_from_url_and_extra(self):
        self.assertEqual(zs.extract_arxiv_id({"url": "https://arxiv.org/abs/2607.19191"}), "2607.19191")
        self.assertEqual(zs.extract_arxiv_id({"extra": "arXiv:2601.00042v3"}), "2601.00042")
        self.assertIsNone(zs.extract_arxiv_id({"title": "no id here"}))


class TestRecencyWeight(unittest.TestCase):
    def test_half_life(self):
        from datetime import datetime, timedelta, timezone
        now = datetime.now(timezone.utc)
        recent = now.strftime("%Y-%m-%dT%H:%M:%SZ")
        old = (now - timedelta(days=60)).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.assertAlmostEqual(zs.recency_weight(recent, 60), 1.0, places=1)
        self.assertAlmostEqual(zs.recency_weight(old, 60), 0.5, places=1)
        self.assertEqual(zs.recency_weight("garbage", 60), 0.5 ** (365 / 60))


class TestScoring(unittest.TestCase):
    def test_topm_with_small_library(self):
        # 라이브러리 2편(3편 미만) — m=min(3,2)=2
        lib = [[1.0, 0.0], [0.0, 1.0]]
        weights = [1.0, 1.0]
        titles = ["A", "B"]
        cand = [[1.0, 0.0]]  # A와 동일 방향
        res = zs.score(cand, lib, weights, titles, 0.0)
        sc, nearest = res[0]
        self.assertEqual(nearest, "A")
        self.assertAlmostEqual(sc, (1.0 + 0.0) / 2)  # top-2 eff = [1,0]

    def test_negative_cosine_clamped(self):
        lib = [[1.0, 0.0]]
        cand = [[-1.0, 0.0]]  # 정반대 → cos=-1 → clamp 0
        sc, nearest = zs.score(cand, lib, [1.0], ["A"], 0.0)[0]
        self.assertEqual(sc, 0.0)


class TestCategoryQuery(unittest.TestCase):
    def test_builds_or_of_categories(self):
        self.assertEqual(zs.build_category_query(["cs.CL", "cs.LG"]), "cat:cs.CL OR cat:cs.LG")


class TestFetchCandidates(unittest.TestCase):
    def test_date_cutoff_exclude_and_pagination_stop(self):
        from datetime import datetime, timedelta, timezone
        now = datetime.now(timezone.utc)
        recent = (now - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
        old = (now - timedelta(days=400)).strftime("%Y-%m-%dT%H:%M:%SZ")
        feed = (
            '<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom">'
            f'<entry><id>http://arxiv.org/abs/2607.00001v1</id><title>recent A</title>'
            f'<summary>sum</summary><published>{recent}</published></entry>'
            f'<entry><id>http://arxiv.org/abs/2607.00002v1</id><title>recent B</title>'
            f'<summary>sum</summary><published>{recent}</published></entry>'
            f'<entry><id>http://arxiv.org/abs/2500.00003v1</id><title>old C</title>'
            f'<summary>sum</summary><published>{old}</published></entry></feed>'
        )
        calls = {"n": 0}

        def fake_http(req, timeout=30, retries=3):
            calls["n"] += 1
            return 200, {}, feed.encode()

        orig = zs._http
        zs._http = fake_http
        try:
            cands = zs.fetch_candidates("cat:cs.LG", 7, {"2607.00002"}, 50)
        finally:
            zs._http = orig
        self.assertEqual([c["arxiv_id"] for c in cands], ["2607.00001"])  # B excluded, C past cutoff
        self.assertEqual(calls["n"], 1)  # short page (3<100) → stop after one fetch


class TestEmbedBatching(unittest.TestCase):
    def test_reassembles_by_index(self):
        # _http 를 몽키패치해서 순서를 뒤집어 응답 → index 재조립 검증
        import json as _json

        def fake_http(req, timeout=30, retries=3):
            payload = _json.loads(req.data.decode())
            n = len(payload["input"])
            data = [{"index": i, "embedding": [float(i + 1)] + [0.0] * (zs.EMBED_DIMS - 1)}
                    for i in range(n)]
            data.reverse()  # 응답 순서 뒤섞기
            return 200, {}, _json.dumps({"data": data}).encode()

        orig = zs._http
        zs._http = fake_http
        try:
            vecs = zs.openrouter_embed(["x", "y", "z"], "k")
        finally:
            zs._http = orig
        # 각 벡터는 정규화되어 첫 성분이 1.0 (단일 비영 성분)
        self.assertEqual(len(vecs), 3)
        for v in vecs:
            self.assertAlmostEqual(v[0], 1.0)


class TestCacheNamespace(unittest.TestCase):
    def test_model_mismatch_rebuilds(self):
        import tempfile, json as _json
        d = tempfile.mkdtemp()
        cache = Path(d) / "cache.json"
        cache.write_text(_json.dumps({
            "schema": zs.CACHE_SCHEMA, "model": "different-model",
            "dimensions": zs.EMBED_DIMS, "preproc": zs.PREPROC_ID,
            "items": {"K1": {"version": 1, "vec": [0.1]}},
        }), encoding="utf-8")
        orig = zs.CACHE_PATH
        zs.CACHE_PATH = cache
        try:
            items = zs.load_cache()
        finally:
            zs.CACHE_PATH = orig
        self.assertEqual(items, {})  # 모델 불일치 → 캐시 무시


if __name__ == "__main__":
    unittest.main()
