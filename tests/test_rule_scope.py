"""Exercise selection, coverage and corrective retrieval without live services."""
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from test_agent import AgentConfig, MemoryStore, MockModel, ReguLensAgent, chunk, objective
from evaluation.baseline import load_retrieval_config, stage10_c
from regulens.agent_retrieval import explicit_locations
from regulens.agent_model import response_schema
from regulens.agent_verifier import ConditionalCrossReferenceSupport
from regulens.rule_scope import rule_links
from regulens.retrieval_targets import rewrite_rejection

RUNS = Path(__file__).resolve().parents[1] / "experiments/runs/dev"
DEV = ["baseline_20261212_223631_496339", "baseline_20261212_224705_134027"]


class ScopeTests(unittest.TestCase):
    def test_scope_vote_is_required_only_for_scoped_reviews(self):
        schema = ConditionalCrossReferenceSupport
        scoped = response_schema("verify", {"scope_question": "What limit?"}, schema)
        self.assertIn("scope_role", scoped["required"])
        self.assertIn("reference_use", scoped["required"])
        self.assertEqual(set(scoped["properties"]["scope_role"]["enum"]),
                         {"direct", "necessary", "independent", "mixed", "unclear"})
        self.assertNotIn("scope_role", response_schema("verify", {}, schema)["required"])

    def test_scope_depends_on_actor_paragraph_and_document(self):
        base = dict(chunk("general", "42", "8"), text="Administrative fines shall apply.", document_id="law")
        limit = dict(base, chunk_id="limit", paragraph="12",
                     text="In the case of SMCs, each fine referred to in paragraphs 7 and 9 shall be lower.")

        def links(actor="SMC", rule=limit):
            question = f"{actor} fine under Article 42(8)"
            return rule_links(question, explicit_locations(question), [base], [rule])

        self.assertEqual(links()[0]["relation"], "outside_scope")
        self.assertEqual(links(rule=dict(limit, text=limit["text"].replace("7", "8")))[0]["relation"],
                         "inside_scope")
        self.assertFalse(links("SME"))
        self.assertFalse(links(rule=dict(limit, document_id="other")))
        self.assertFalse(links(rule=dict(limit, text=limit["text"].replace("7 and 9", "7 and 9 of Article 30"))))

    def test_override_selection_and_invalid_vote(self):
        base = dict(chunk(), document_id="law")
        other = dict(base, chunk_id="b", article="9", rank=2)
        override = dict(base, chunk_id="c", paragraph="2", rank=30, text="Notwithstanding paragraph 1, a limit applies.")
        config = SimpleNamespace(target_planner="bilingual", evidence_recovery=True,
                                 embedding=SimpleNamespace(path="mock"))
        agent = ReguLensAgent(SimpleNamespace(config=config), None, evidence=MemoryStore(), config=AgentConfig(top_k=2))
        state = dict(strategy="E", target_planning={"status": "planned"}, original_question="What limit?",
                     explicit_locations=[], work=["q1"], sub_queries=[dict(objective("q1", "What limit?"), status="searched")],
                     merged_chunks=[], coverage_assessments=[], graded_chunks=[], evidence_selection={})
        batch = dict(subquery_id="q1", round=1, hits=[base, other, override])
        tokenizer = SimpleNamespace(encode=lambda text, **_: SimpleNamespace(ids=text.split()))
        with patch("regulens.agent.tokenizer_at", return_value=tokenizer):
            state["merged_chunks"] = agent._merge(state, [batch], [], selection=state["evidence_selection"])
        self.assertEqual(state["evidence_selection"]["recovered_candidates"], ["c"])
        state.update(agent._grade(state, lambda _, data, schema: schema(**MockModel().grade(data))))
        for vote, expected in [("c1", "Covered"), ("c99", "Missing")]:
            def assess(_, data, schema):
                self.assertEqual(data["rule_links"][0]["special"], "c2")
                return schema(subquery_id="q1", supporting_chunk_ids=[vote], coverage_status="Covered",
                              reasoning="base", missing_information="")
            result, = agent._coverage(state, assess)["coverage_assessments"]
            self.assertEqual(result["coverage_status"], expected)
            self.assertEqual(result["supporting_chunk_ids"], ["a", "c"] if expected == "Covered" else [])

        def partial(_, data, schema):
            return schema(subquery_id="q1", supporting_chunk_ids=["c1"], coverage_status="Partially Covered",
                          reasoning="another requirement", missing_information="timing")
        result, = agent._coverage(state, partial)["coverage_assessments"]
        self.assertEqual(result["coverage_status"], "Partially Covered")

    def test_global_fallback_compares_only_the_graded_pair_and_rebinds_for_generation(self):
        question = "For an SMC using prohibited AI practices, is the fine capped at the lower amount?"
        rows = [dict(chunk(str(i), article, paragraph), text=text, rank=i, document_id="law", source_file="law.xml")
                for i, (article, paragraph, text) in enumerate([
                    ("41", "1", "Administrative fines for prohibited AI practices are a fixed amount."),
                    ("42", "2", "Prohibited AI practices incur administrative fines, whichever is higher."),
                    ("42", "3", "In the case of SMEs, each fine referred to in this Article shall be lower."),
                    ("42", "3a", "In the case of SMCs, each fine referred to in paragraphs 4 and 5 shall be lower."),
                ], 1)]
        config = SimpleNamespace(target_planner="bilingual", evidence_recovery=True,
                                 embedding=SimpleNamespace(path="mock"))
        agent = ReguLensAgent(SimpleNamespace(config=config), None, evidence=MemoryStore(rows))
        state = dict(strategy="E", target_planning={"status": "global_fallback"}, original_question=question,
                     explicit_locations=[], work=["q1"], sub_queries=[dict(objective("q1", question), status="searched")],
                     merged_chunks=[], coverage_assessments=[], graded_chunks=[], evidence_selection={},
                     verification_result={})
        batch = dict(subquery_id="q1", round=1, hits=rows)
        tokenizer = SimpleNamespace(encode=lambda text, **_: SimpleNamespace(ids=text.split()))
        with patch("regulens.agent.tokenizer_at", return_value=tokenizer):
            state["merged_chunks"] = agent._merge(state, [batch], [], selection=state["evidence_selection"])
        state.update(agent._grade(state, lambda _, data, schema: schema(**MockModel().grade(data))))

        def assess(_, data, schema):
            self.assertEqual([r["paragraph"] for r in data["evidence"]], ["2", "3a"])
            self.assertEqual(data["rule_links"][0]["relation"], "outside_scope")
            return schema(subquery_id="q1", supporting_chunk_ids=["c2"], coverage_status="Covered",
                          reasoning="untrusted rationale", missing_information="")

        state.update(agent._coverage(state, assess))
        captured = {}
        with self.assertRaises(StopIteration):
            agent._generate(state, Mock(side_effect=StopIteration), observation=captured)
        request = captured["request"]
        self.assertEqual(len(request["evidence"]), 2)
        self.assertIn("不在列举范围内", request["scope_check"][0])
        self.assertIn("第3a款", request["citation_guidance"])
        self.assertNotIn("untrusted rationale", str(request))

        state["graded_chunks"][-1]["relevance"] = "Irrelevant"
        result, = agent._coverage(state, lambda _, data, schema: schema(**MockModel().coverage(data)))[
            "coverage_assessments"]
        self.assertEqual(result["coverage_status"], "Partially Covered")
        self.assertNotIn("4", result["supporting_chunk_ids"])

    @unittest.skipUnless(all((RUNS / run / "observations").is_dir() for run in DEV), "Dev traces unavailable")
    def test_archived_first_retrieval(self):
        agent = ReguLensAgent(SimpleNamespace(config=stage10_c(load_retrieval_config())), None, evidence=MemoryStore())
        for run in DEV:
            for case, relation, required in [("a08", "conditional_override", {"1a", "1b"}),
                                             ("a10", "inside_scope", {"4", "5", "6a"}),
                                             ("x78", "outside_scope", {"3", "6a"})]:
                with self.subTest(run=run, case=case):
                    path = RUNS / run / "observations" / f"{case}.json"
                    state = json.loads(path.read_text(encoding="utf8"))["agent"]
                    first = next(e for e in state["execution_trace"] if e["node"] == "retrieve")
                    state.update(merged_chunks=[], coverage_assessments=[], graded_chunks=[], evidence_selection={})
                    metrics = {}
                    rows = agent._merge(state, first["retrieved_chunks"], [], selection=metrics)
                    self.assertEqual({r["relation"] for r in metrics["rule_links"]}, {relation})
                    linked = {r[key] for r in metrics["rule_links"] for key in ("base", "special")}
                    self.assertEqual({r["paragraph"] for r in rows if r["chunk_id"] in linked}, required)
                    self.assertEqual(set(metrics["recovered_candidates"]), linked - set(first["merged_chunk_ids"]))


class PlannedModel(MockModel):
    def bilingual_targets(self, data):
        return {"targets": [dict(target_id="q1", target_description="limits", original_language="en",
                                 original_query=data["original_question"], corpus_language_query="SMC limits",
                                 target_type="penalty")]}


class CorrectionTests(unittest.TestCase):
    def run_agent(self, alternate):
        model = PlannedModel(rewrite=lambda _: dict(english_semantic_query="Article 99(6a) fine",
                                                     sparse_query="中文", rerank_query=alternate))
        def retrieve(question, targets, *, top_k, metrics):
            metrics.update(ranking=[], target_rankings={"q1": {"ranking": []}})
        retriever = SimpleNamespace(config=SimpleNamespace(target_planner="bilingual"),
                                    retrieve_objectives=Mock(side_effect=retrieve))
        agent = ReguLensAgent(retriever, model, evidence=MemoryStore())
        with patch.object(agent, "_merge", return_value=[]):
            state = agent.invoke("SMC fine under Article 99(4)?")
        events = [e for e in state["execution_trace"] if e["node"] == "correct"]
        return state, events, retriever.retrieve_objectives

    def test_valid_alternative_retrieves_once_and_duplicate_stops(self):
        state, events, calls = self.run_agent("SMC administrative fine")
        self.assertEqual(calls.call_count, 2)
        self.assertEqual(calls.call_args.args[1]["q1"]["rerank_query"], "SMC administrative fine")
        self.assertEqual([d["reason"] for d in events[0]["rewrite_decisions"]],
                         ["new_location", "non_english", "queued"])
        self.assertEqual(events[1]["rewrite_decisions"][-1]["reason"], "duplicate")
        self.assertEqual(state["corrections"], {"q1": 2})
        self.assertEqual(state["status"], "insufficient_evidence")

    def test_no_empty_retry_or_actor_substitution(self):
        state, events, calls = self.run_agent("SME fine")
        self.assertEqual(calls.call_count, 1)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["rewrite_decisions"][-1]["reason"], "actor_mismatch")
        self.assertEqual(state["rewrite_count"], 1)
        self.assertEqual(rewrite_rejection("fine 123", "fine", []), "new_number")

