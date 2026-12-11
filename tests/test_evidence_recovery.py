"""Focused tests for Stage 10 evidence recovery."""
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest import TestCase

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from regulens.dual_retrieval import select_covered_evidence, select_evidence
from regulens.retrieval_targets import refine_target_query


def row(cid, article, size, goal, rank, atoms=None):
    return dict(chunk_id=cid, article=article, document_id="reg", source_file="ai.xml",
                source_segment_ids=[cid], text="token " * size,
                atomic_chunk_ids=atoms or [cid], retrieval_sources=[dict(subquery_id=goal, rank=rank)])


class EvidenceRecoveryTests(TestCase):
    def test_skip_oversized_and_keep_novel_atoms_under_budget(self):
        rows = [
            row("passage", "a", 2500, "q1", 1, ["one", "two"]),
            row("oversize", "b", 3000, "q2", 1),
            row("two", "a", 5, "q1", 2),
            row("new", "b", 10, "q2", 2),
        ]
        tokenizer = SimpleNamespace(encode=lambda text, **_: SimpleNamespace(ids=text.split()))
        prefix, _ = select_evidence(rows, tokenizer, 10)
        self.assertEqual([item["chunk_id"] for item in prefix], ["passage"])
        trace = {}
        covered, tokens = select_covered_evidence(rows, tokenizer, 10, metrics=trace)
        self.assertEqual([item["chunk_id"] for item in covered], ["passage", "new"])
        self.assertEqual(tokens, 2510)
        self.assertEqual(trace["token_blocked_ids"], ["oversize"])
        self.assertEqual([item["objective"] for item in trace["choices"]], ["q1", "q2"])

    def test_refines_disclosure_and_penalty_as_separate_queries(self):
        question = "What must a chatbot provider disclose, and what is the fine?"
        target = dict(target_type="obligation", target_description="disclose to users",
                      original_query="what to disclose", corpus_language_query="chatbot disclosures")
        obligation = refine_target_query(question, target)
        fine = refine_target_query(question, dict(target, target_type="penalty"))
        self.assertIn("interact directly with natural persons", obligation)
        self.assertIn("transparency obligations", fine)
        self.assertNotIn("Article", obligation + fine)
        self.assertEqual(refine_target_query("Define a chatbot.", target), target["corpus_language_query"])
