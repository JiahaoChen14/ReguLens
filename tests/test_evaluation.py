import json
from pathlib import Path
from types import SimpleNamespace
import unittest

from evaluation.dataset import load_dataset, select_cases
from evaluation.diagnostics import corrective_observation, corrective_scores, cross_observations
from evaluation.metrics import citation_facts, coverage_summary, evidence_scores, planning, refusal, retrieval
from evaluation.ragas_eval import RagasJudge
from evaluation.reviews import AnswerReview, CaseReview, answer_scores, coverage_pairs
from evaluation.scoring import evaluate
from regulens.retrieval_data import Corpus


class Stage05Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.corpus = Corpus.active()
        cls.chunks = {chunk["chunk_id"]: chunk for chunk in cls.corpus.chunks()}
        _, cls.cases = load_dataset(Path("evaluation/datasets/agent_quality_v1.jsonl"), cls.corpus, cls.chunks)
        cls.by_id = {case.question_id: case for case in cls.cases}

    def test_release_and_draft_gate(self):
        self.assertEqual(len(self.cases), 46)
        self.assertEqual(len({case.question_group_id for case in self.cases}), 30)
        self.assertEqual(len(select_cases(self.cases, "dev", True)), 21)
        with self.assertRaisesRegex(ValueError, "Human Verified"):
            select_cases(self.cases, "dev")
        with self.assertRaisesRegex(ValueError, "development"):
            select_cases(self.cases, "test", True)

    def test_partial_path_and_alternative(self):
        groups = [SimpleNamespace(group_id="a", role="required", alternatives=[["a1", "a2"], ["a3"]]),
                  SimpleNamespace(group_id="b", role="required", alternatives=[["b1"]])]
        self.assertEqual(evidence_scores(groups, ["a1", "b1"])["gold_group_recall"]["value"], .5)
        scores = evidence_scores(groups, ["a3", "b1"])
        self.assertEqual(scores["chunk_recall"]["value"], 1)
        self.assertEqual(scores["full_recall"]["value"], 1)

    def test_article_is_distinct_from_paragraph_recall(self):
        case = self.by_id["s06-zh"]
        wrong = self.by_id["s07-zh"].expected_chunk_ids[0]
        scores = retrieval(case, [{"chunk_id": wrong}], self.chunks, [1, 3])
        self.assertEqual(scores["article_recall@1"]["value"], 1)
        self.assertEqual(scores["chunk_recall@1"]["value"], 0)
        self.assertEqual(scores["mrr@3"]["value"], 0)

    def test_semantic_matching_uses_reviewed_edges(self):
        case = self.by_id["x73-zh"]
        state = {"sub_queries": [{"subquery_id": "g7", "dependencies": []},
                                 {"subquery_id": "g8", "dependencies": ["g7"]}]}
        self.assertEqual(planning(case, state, {"g7": "q1", "g8": "q2"})["dependency_f1"]["value"], 1)
        scores = planning(case, state, {"g8": "q2"})
        self.assertEqual(scores["decomposition_f1"]["value"], .5)
        self.assertEqual(scores["dependency_f1"]["value"], 0)

    def test_coverage_alternative_support_and_false_covered_denominator(self):
        review = CaseReview.model_validate({"reviewer": "unit-test", "date": "2026-12-10", "coverage": [
            {"subquery_id": "q1", "trace_index": 1, "supporting_chunk_ids": ["alternate"],
             "missing_information": "second condition", "expected_coverage": "Partially Covered",
             "reasoning": "An independently assessed alternative supplies one condition."}
        ]})
        trace = [{"node": "retrieve", "merged_chunk_ids": ["alternate"]},
                 {"node": "coverage", "coverage_assessments": [{"subquery_id": "q1", "coverage_status": "Covered"}]}]
        label = list(coverage_pairs(review, trace))[0]
        result = coverage_summary([(label["expected_coverage"], label["actual_coverage"]), ("Covered", "Covered")])
        self.assertEqual(result["scores"]["accuracy"]["value"], .5)
        self.assertEqual(result["scores"]["false_covered_rate"], {"value": 1., "numerator": 1, "denominator": 1})
        with self.assertRaises(ValueError):
            list(coverage_pairs(review, [{"node": "retrieve", "merged_chunk_ids": []}, trace[1]]))

    def test_citation_fields_and_quote(self):
        chunk = self.chunks[self.by_id["s02-zh"].expected_chunk_ids[0]]
        cite = {k: chunk[k] for k in ("article", "paragraph", "annex", "recital", "document_version", "celex", "chunk_id")}
        cite["quote"] = chunk["text"]
        state = {"claims": [{"citations": [cite, {**cite, "article": "2"}, {**cite, "quote": ""}]}]}
        rows = citation_facts(state, self.chunks)
        self.assertEqual([r["correct"] for r in rows], [True, False, False])
        self.assertTrue(all(r["exists"] for r in rows))

    def test_confirmed_citation_relation_accepts_verified_alternative(self):
        case = self.by_id["s02-zh"]
        original = next(row for row in self.chunks.values() if row["recital"] == "179")
        cite = {k: original[k] for k in ("article", "paragraph", "annex", "recital", "celex",
                                        "document_version", "chunk_id")}
        cite["quote"] = original["text"]
        state = {"claims": [{"citations": [cite]}]}
        review = AnswerReview.model_validate({
            "claims": [{"claim": 1, "legally_correct": True, "supported_by_citations": True,
                        "faithful_to_context": True, "reasoning": "Test fixture for the general date only."}],
            "complete_gold_claim_ids": ["c1"],
            "relations": [{"gold_claim_id": "c1", "group_id": "g1", "claim": 1, "citations": [1],
                           "reasoning": "Test fixture for an alternate source supporting the general date."}],
            "citation_pairs": [{"claim": 1, "citation": 1, "support": "Supported", "reasoning": "Test label."}],
        })
        self.assertNotIn(original["chunk_id"], case.expected_chunk_ids)
        scores = answer_scores(case, state, self.chunks, review)
        self.assertEqual(scores["citation_recall"]["value"], 1)

    def test_refusal_excludes_system_error(self):
        case = self.by_id["u03-zh"]
        self.assertEqual(refusal(case, {"status": "error"}), {})
        self.assertEqual(refusal(case, {"status": "answered"})["unsafe_answer_rate"]["value"], 1)
        self.assertEqual(refusal(case, {"status": "insufficient_evidence"})["correct_refusal_rate"]["value"], 1)

    def test_corrective_observation_survives_json_roundtrip(self):
        case = self.by_id["s02-zh"]
        chunk = self.chunks[case.expected_chunk_ids[0]]
        other = self.chunks[self.by_id["s05-zh"].expected_chunk_ids[0]]
        before = {"subquery_id": "q1", "round": 1, "queries": {"query": "before"},
                  "hits": [{**other, "rank": 1}], "metrics": {}}
        after = {"subquery_id": "q1", "round": 2, "queries": {"query": "after"},
                 "hits": [{**chunk, "rank": 1}], "metrics": {}}
        state = {"execution_trace": [
            {"node": "retrieve", "retrieved_chunks": [before]},
            {"node": "correct", "rewrite_count": 1, "pending_queries": [{"subquery_id": "q1", "query": "after"}]},
            {"node": "retrieve", "retrieved_chunks": [after]}],
            "retrieved_chunks": [before, after], "coverage_assessments": []}
        data = corrective_observation(json.loads(json.dumps(state)), {"top_k": 1, "article_cap": 1})
        self.assertEqual(data["resolved_targets"], ["q1"])
        self.assertEqual(corrective_scores(case, data, [])["corrective_recovery_rate"]["value"], 1)

    def test_cross_rejects_fabricated_edge(self):
        source = self.chunks[self.by_id["s21-zh"].expected_chunk_ids[0]]
        edge = {"source_chunk_id": source["chunk_id"], "chunk": source, "reference_id": "invented"}
        state = {"execution_trace": [{"node": "cross", "merged_chunk_ids": [source["chunk_id"]],
                                     "cross_reference_chunks": [edge]}]}
        store = SimpleNamespace(references={s: [] for s in source["source_segment_ids"]})
        with self.assertRaisesRegex(ValueError, "Stage 02"):
            cross_observations(state, store, self.chunks)

    def test_draft_does_not_emit_formal_metrics(self):
        case = self.by_id["s02-zh"]
        raw = {"retrieval": {"hits": [self.chunks[case.expected_chunk_ids[0]]]}}
        options = {"kind": "draft_capture", "stages": ["retrieval"]}
        self.assertFalse(evaluate(case, raw, options, self.chunks)["metrics"])
        options.update(kind="formal", retrieval={"cutoffs": [1], "evaluation_mode": "bm25"})
        with self.assertRaisesRegex(ValueError, "ineligible"):
            evaluate(case, raw, options, self.chunks)
        # Exercise the formal aggregation path with a test-only verified flag.
        fixture = case.model_copy(update={"verification_status": "Human Verified"})
        scores = evaluate(fixture, raw, options, self.chunks)["metrics"]
        self.assertEqual(scores["retrieval.full_recall@1"]["value"], 1)

    def test_ragas_availability_reflects_completed_metrics(self):
        class WorkingMetric:
            async def ascore(self, **inputs):
                return SimpleNamespace(value=1.0)

        judge = object.__new__(RagasJudge)
        judge.metrics = dict.fromkeys(("faithfulness", "answer_relevancy", "context_precision", "context_recall"),
                                      WorkingMetric())
        case = SimpleNamespace(question="What color is the tag?", reference_answer="The tag is blue.")
        state = {"status": "answered", "answer": case.reference_answer,
                 "merged_chunks": [{"text": case.reference_answer}]}
        # The stub returns immediately, so this unit check needs no Windows socket-based event loop.
        pending = judge._score(case, state, [{"excerpts": [case.reference_answer]}])
        with self.assertRaises(StopIteration) as completed:
            pending.send(None)
        result = completed.exception.value
        self.assertEqual(result["availability"], "scored")
        self.assertTrue(all(item["value"] == 1.0 for item in result["metrics"].values()))
