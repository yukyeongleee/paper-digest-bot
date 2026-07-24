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


class TestInterestParsing(unittest.TestCase):
    def test_excludes_low_interest_and_history(self, tmp=None):
        import tempfile, os
        content = (
            "# 프로필\n\n## 그룹 A\n"
            "- tree-structured code generation\n"
            "- diffusion language models\n"
            "## 낮은 관심\n"
            "- should be excluded application study\n"
            "## 피드백 반영 이력\n"
            "- 2026-07-23: created\n"
        )
        d = tempfile.mkdtemp()
        p = Path(d) / "interests.md"
        p.write_text(content, encoding="utf-8")
        orig = zs.INTERESTS_PATH
        zs.INTERESTS_PATH = p
        try:
            kws = zs.load_interest_keywords()
        finally:
            zs.INTERESTS_PATH = orig
        self.assertIn("tree-structured code generation", kws)
        self.assertIn("diffusion language models", kws)
        self.assertFalse(any("excluded" in k for k in kws))
        self.assertFalse(any("2026-07-23" in k for k in kws))


class TestBuildQueries(unittest.TestCase):
    def test_groups_into_or_queries(self):
        kws = ["a phrase one", "b phrase two", "c phrase three", "d phrase four"]
        qs = zs.build_queries(kws, [])
        self.assertLessEqual(len(qs), zs.MAX_ARXIV_QUERIES)
        self.assertIn('all:"a phrase one"', qs[0])
        self.assertIn(" OR ", qs[0])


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
