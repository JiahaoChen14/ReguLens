"""Regression checks for Stage 03 scoring, filters and index identity."""
from dataclasses import replace
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from regulens.bm25 import BM25Index, build_bm25, tokenize
from regulens.dense import _read_manifest
from regulens.retrieval import Retriever
from regulens.retrieval_config import load_retrieval_config
from regulens.retrieval_data import Corpus, IndexStateError, filters, point_id, write_json
from regulens.rrf import fuse


def passage(chunk_id, article, paragraph, text):
    return {"chunk_id": chunk_id, "article": article, "paragraph": paragraph, "text": text}


class RetrievalTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.config = replace(load_retrieval_config(), directory=Path(temporary.name))
        self.corpus = SimpleNamespace(identity={"data_version": "v1", "data_sha256": "a"})
        self.first = passage("a", "6", "2", "High-risk AI systems referred to in Annex III")
        self.second = passage("b", "43", "1", "Conformity assessment procedures")

    def test_legal_tokenization(self):
        terms = tokenize("Art. 6 ( 2 ) Annex 3 Regulation (EU) 2024 / 1689 high‑risk AI systems")
        self.assertTrue({"article:6:2", "annex:iii", "eu:2024/1689", "ai", "high_risk_ai_system"} <= set(terms))
        self.assertIn("conformity_assessment", tokenize("Conformity assessment"))

    def test_bm25_round_trip_and_filter(self):
        chunks = [self.second, self.first]
        path, reused = build_bm25(self.config, self.corpus, chunks)
        self.assertFalse(reused)
        self.assertEqual((path, True), build_bm25(self.config, self.corpus, list(reversed(chunks))))
        index = BM25Index.load(self.config, self.corpus)
        self.assertEqual(index.search("Article 6(2)", 1, {})[0][0], self.first)
        self.assertFalse(index.search("Article 6(2)", 1, filters(43, {"paragraph": 2})))
        changed = SimpleNamespace(identity={**self.corpus.identity, "data_sha256": "b"})
        with self.assertRaises(IndexStateError):
            BM25Index.load(self.config, changed)

    def test_filter_normalizes_aliases_and_rejects_conflicts(self):
        self.assertEqual(filters(6, {"paragraph": "(2)", "CELEX": "abc", "annex": 3}),
                         {"article": "6", "paragraph": "2", "celex": "abc", "annex": "III"})
        with self.assertRaises(ValueError):
            filters(6, {"article": 5})
        with self.assertRaises(ValueError):
            filters(metadata_filter=["article"])

    def test_rrf_preserves_original_ranks_and_deduplicates(self):
        ranking = fuse([(self.first, 0.8), (self.first, 0.7), (self.second, 0.5)],
                       [(self.second, 12.0)], 60)
        winner, runner_up = ranking
        self.assertEqual(winner.chunk, self.second)
        self.assertEqual((winner.dense_rank, winner.bm25_rank, winner.rrf_rank), (3, 1, 1))
        self.assertAlmostEqual(winner.rrf_score, 1 / 63 + 1 / 61)
        self.assertEqual(runner_up.dense_score, 0.8)
        self.assertIsNone(runner_up.bm25_score)
        with self.assertRaises(IndexStateError):
            fuse([(self.first, 0.8)], [({**self.first, "text": "corrupt"}, 12)], 60)

    def test_dense_manifest_guards_data_and_point_identity(self):
        name = self.config.collection + "__test"
        manifest = {**self.corpus.identity, "physical_collection": name}
        write_json(self.config.manifest, manifest)
        self.assertEqual(_read_manifest(self.config, self.corpus.identity), manifest)
        with self.assertRaises(IndexStateError):
            _read_manifest(self.config, {**self.corpus.identity, "data_sha256": "b"})
        self.assertEqual(point_id("a"), point_id("a"))
        self.assertNotEqual(point_id("a"), point_id("b"))

    def test_unified_bm25_uses_split_query_and_keeps_original(self):
        corpus = Corpus.active()
        build_bm25(self.config, corpus, [self.first, self.second])
        metrics = {}
        with Retriever(self.config) as retriever:
            hits = retriever.retrieve(
                "高风险系统", sparse_query="Annex III", retrieval_mode="bm25",
                article_filter=6, metadata_filter={"paragraph": 2}, metrics=metrics,
            )
            self.assertEqual(len(hits), 1)
            (hit,) = hits
            self.assertEqual(hit["chunk_id"], "a")
            self.assertEqual(hit["rank"], 1)
            self.assertEqual(hit["retrieval_score"], hit["bm25_score"])
            self.assertIsNone(hit["dense_rank"])
            self.assertEqual(metrics["query"], "高风险系统")
            self.assertEqual(metrics["sparse_query"], "Annex III")


if __name__ == "__main__":
    unittest.main()
