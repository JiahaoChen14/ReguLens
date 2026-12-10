"""Regressions for the Stage 03.2 Gold mapping and paired scoring."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

from evaluate_external_benchmark import BILINGUAL, FIXTURES, ORIGINAL, grade, query_args
from regulens.external_benchmark import embedded_passage, map_reference, prepare
from regulens.retrieval_data import Corpus


class ExternalBenchmarkTests(unittest.TestCase):
    def test_checked_in_sources_and_current_snapshot(self):
        manifest, questions, mapping = prepare(ORIGINAL, BILINGUAL, FIXTURES, Corpus.active().chunks())
        self.assertEqual([case["count"] for case in manifest["files"].values()], [45, 11, 67])
        self.assertEqual(len(questions), 123)
        by_id = {row["question_id"]: row for row in mapping}
        self.assertEqual(sum(row["status"] == "mapped" for row in mapping), 110)
        self.assertEqual(by_id["m04"]["status"], "excluded_superseded")
        self.assertEqual(len(by_id["m04"]["references"]), 2)
        self.assertEqual(by_id["s15"]["version_status"], "current_evidence_verified")
        self.assertEqual(len(by_id["m12"]["gold_chunk_ids"]), 5)
        self.assertEqual(by_id["u01"]["gold_chunk_ids"], [])
        self.assertEqual(by_id["x74"]["references"][0]["evidence_matches"][0]["origin"], "formex_xml")

    def test_unresolved_point_cannot_match_sibling(self):
        sibling = {"article": "50", "paragraph": "1", "annex": None, "point": "a",
                   "subpoint": None, "text": "Target phrase appears here."}
        mapped = map_reference("art_50(1)(b)", [sibling], ["Target phrase"])
        self.assertEqual(mapped["status"], "no_exact_location")
        self.assertEqual(mapped["chunks"], [])
        self.assertEqual(embedded_passage("(c) Times\n(i) First\n(ii) Second\n(d) Other", ["c", "ii"]), "Second")

    def test_split_references_and_shared_chunk(self):
        def ref(name, *ids):
            return {"gold_ref": name, "chunks": [{"chunk_id": chunk_id} for chunk_id in ids]}

        refs = [ref("A", "1", "2"), ref("B", "3"), ref("C", "3")]
        partial = grade(["1", "3", "4"], refs, "multi_hop")
        self.assertEqual(partial["recall@5"], 2 / 3)
        self.assertEqual(partial["full_recall@10"], 0)
        self.assertEqual(partial["precision@5"], 2 / 5)
        complete = grade(["1", "3", "2"], refs, "multi_hop")
        self.assertEqual(complete["full_recall@5"], 1)
        self.assertAlmostEqual(complete["ndcg@10"], 1)

    def test_chinese_track_uses_same_english_sparse_query(self):
        question = {"query_en": "Who?", "query_zh": "谁？"}
        zh = query_args(question, "zh")
        self.assertEqual(zh["sparse_query"], query_args(question, "en")["sparse_query"])
        self.assertEqual(zh["dense_query"], question["query_zh"])
        self.assertEqual(zh["rerank_query"], question["query_zh"])


if __name__ == "__main__":
    unittest.main()
