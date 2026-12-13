"""Control the model and retriever at Stage 04's injected boundaries."""
from collections import defaultdict
import json
from pathlib import Path
import sys
from threading import Barrier
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from regulens.agent import AgentConfig, ReguLensAgent, source_excerpts
from regulens.agent_model import ModelReply
from regulens.agent_retrieval import SnapshotEvidence, explicit_locations, matches_location, round_robin, rule_plan
from regulens.agent_schema import AnswerClaim, Plan
from regulens.agent_verifier import COORDINATES, verify_claims
from regulens.knowledge import active_snapshot, query


def chunk(cid="a", article="6", paragraph="1"):
    return {"chunk_id": cid, "article": article, "paragraph": paragraph, "annex": None, "recital": None,
            "celex": "02024R1689-20260727", "document_version": "001.001", "language": "en",
            "text": "Providers shall perform an assessment.", "title": None, "source_url": "https://eur-lex.europa.eu",
            "retrievable": True, "rank": 1, "dense_score": 0.9, "bm25_score": 1.3, "rrf_score": 0.5,
            "reranker_score": 0.98, "source_segment_ids": []}


class MemoryStore:
    def __init__(self, rows=()):
        self.rows = {row["chunk_id"]: row for row in rows}

    def get_chunk(self, chunk_id):
        return self.rows.get(chunk_id)

    def has_location(self, location):
        return any(matches_location(row, location) for row in self.rows.values())

    def expand(self, *args, **kwargs):
        return []


class FakeRetriever:
    def __init__(self, handler):
        self.handler = handler
        self.calls = []

    def retrieve(self, *, metrics, **kwargs):
        self.calls.append(kwargs)
        metrics["total_ms"] = 0.1
        return self.handler(kwargs)


def objective(qid, question, deps=()):
    return {"subquery_id": qid, "question": question, "purpose": question, "dependencies": list(deps),
            "expected_evidence": question}


class MockModel:
    def __init__(self, **overrides):
        self.overrides = overrides
        self.inputs = defaultdict(list)

    def complete(self, stage, system, data, schema):
        self.inputs[stage].append(data)
        answer = self.overrides.get(stage, getattr(self, stage))(data)
        return ModelReply(json.dumps(answer), 5, 6)

    def understand(self, data):
        return {"intent": "研究法规", "needs_regulation": True, "multiple_goals": False, "cross_reference": False}

    def decompose(self, data):
        return {"task_type": "Single-hop", "sub_queries": [objective("q1", "model paraphrase")]}

    def expand(self, data):
        qid = data["objective"]["subquery_id"]
        return {"english_semantic_query": f"AI assessment {qid}", "sparse_query": f"assessment {qid}",
                "rerank_query": f"AI Act assessment {qid}"}

    def grade(self, data):
        return {"grades": [{"chunk_id": row["chunk_id"], "relevance": "Relevant"} for row in data["chunks"]]}

    def coverage(self, data):
        return {"subquery_id": data["objective"]["subquery_id"], "coverage_status": "Covered",
                "supporting_chunk_ids": [row["chunk_id"] for row in data["evidence"]],
                "missing_information": "", "reasoning": "Directly stated"}

    def rewrite(self, data):
        return {"english_semantic_query": "provider obligations and conformity", "sparse_query": "conformity obligation",
                "rerank_query": "provider obligations"}

    def generate(self, data):
        row = data["evidence"][0]
        cites = {"chunk_id": row["chunk_id"], "excerpt_id": next(iter(row["excerpts"]))}
        return {"claims": [{"section": "主要义务", "kind": "法规规定", "text": "提供者应进行评估。",
                            "subquery_ids": [q["subquery_id"] for q in data["objectives"]], "citations": [cites]}]}

    def verify(self, data):
        return {"supported": True, "reasoning": "Supported by quote", "scope_role": "direct"}


class AgentTests(unittest.TestCase):
    def agent(self, model=None, retriever=None, config=None, store=None):
        model = model or MockModel()
        retriever = retriever or FakeRetriever(lambda _: [chunk()])
        return ReguLensAgent(retriever, model, config=config, evidence=store or MemoryStore([chunk()]))

    def test_chinese_question_dense_preserves_user_text_and_quotes(self):
        agent = self.agent()
        original = "  提供者承担什么义务？  "
        result = agent.invoke(original)
        self.assertEqual(result["original_question"], original)
        self.assertEqual(result["input_language"], "zh")
        self.assertEqual(result["status"], "answered")
        self.assertEqual(agent.retriever.calls[0]["dense_query"], original)
        self.assertEqual(agent.retriever.calls[0]["retrieval_mode"], "hybrid_rerank")
        self.assertIn("Providers shall perform", result["answer"])
        self.assertEqual(result["claims"][0]["evidence_chunk_ids"], ["a"])
        self.assertEqual(result["token_usage"]["input"], result["llm_calls"] * 5)
        json.dumps(result, ensure_ascii=False, allow_nan=False)

    def test_english_question_single_hop_stays_one_query(self):
        result = self.agent().invoke("What assessment and documentation must a provider complete?")
        self.assertEqual(result["input_language"], "en")
        self.assertEqual(result["task_type"], "Single-hop")
        self.assertEqual(len(result["sub_queries"]), 1)
        self.assertEqual(result["retriever_calls"], 1)

    def test_explicit_locations(self):
        self.assertEqual(explicit_locations("Article 6(2), Paragraph 3 and Annex III"),
                         [{"kind": "article", "number": "6", "article": None},
                          {"kind": "paragraph", "number": "2", "article": "6"},
                          {"kind": "paragraph", "number": "3", "article": "6"},
                          {"kind": "annex", "number": "III", "article": None}])
        self.assertEqual(explicit_locations("第 6 条第 2 款和附件3")[1]["article"], "6")
        result = self.agent().invoke("Article 6(1)?")
        self.assertEqual(result["explicit_locations"][1]["number"], "1")

    def test_dependencies_are_planned_after_prerequisite_coverage(self):
        model = MockModel(decompose=lambda _: {"task_type": "Multi-hop",
                          "sub_queries": [objective("q1", "classify"), objective("q2", "obligations", ["q1"])]})
        result = self.agent(model).invoke("Classify and then establish obligations.")
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["retrieval_round"], 2)
        self.assertEqual(model.inputs["expand"][1]["prerequisites"][0]["evidence"][0]["text"], chunk()["text"])
        self.assertEqual(result["sub_queries"][1]["dependencies"], ["q1"])
        request = model.inputs["generate"][0]
        self.assertEqual(request["original_question"], result["original_question"])
        self.assertEqual(request["objectives"], [
            {key: q[key] for key in ("subquery_id", "question", "purpose", "dependencies")}
            for q in result["sub_queries"]
        ])
        self.assertIn("dense_query", result["sub_queries"][0])

    def test_incomplete_prerequisite_blocks_downstream_and_generation(self):
        model = MockModel(decompose=lambda _: {"task_type": "Multi-hop",
                          "sub_queries": [objective("q1", "classify"), objective("q2", "obligations", ["q1"])]})
        agent = self.agent(model, FakeRetriever(lambda _: []), AgentConfig(max_rewrites=0))
        result = agent.invoke("Classify and then establish obligations.")
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertEqual(result["sub_queries"][1]["status"], "blocked")
        self.assertEqual(len(model.inputs["expand"]), 1)
        self.assertEqual(model.inputs["generate"], [])

    def test_dependency_schema_rejects_forward_edges(self):
        with self.assertRaises(ValueError):
            Plan(task_type="Multi-hop", sub_queries=[objective("q1", "A", ["q2"]), objective("q2", "B")])

    def test_plan_reconciles_declared_type_with_real_objectives(self):
        plan = Plan(task_type="Single-hop", sub_queries=[objective("q1", "A"), objective("q2", "B")])
        self.assertEqual(plan.task_type, "Multi-hop")

    def test_schema_failure_retries_once_and_keeps_original_rerank_context(self):
        model = MockModel()
        model.overrides["expand"] = lambda data: {} if len(model.inputs["expand"]) == 1 else MockModel().expand(data)
        agent = self.agent(model)
        question = "What obligation applies?"
        result = agent.invoke(question)
        expansion = next(row for row in result["execution_trace"] if row["node"] == "expand")
        self.assertEqual(len(expansion["llm_calls"]), 2)
        self.assertTrue(expansion["llm_calls"][0]["schema_issues"])
        self.assertEqual(result["status"], "answered")
        self.assertEqual(agent.retriever.calls[0]["rerank_query"], question)

    def test_independent_goals_enter_retriever_concurrently(self):
        gate = Barrier(2)

        def retrieve(_):
            gate.wait(timeout=3)
            return [chunk()]

        model = MockModel(decompose=lambda _: {"task_type": "Multi-hop",
                          "sub_queries": [objective("q1", "classify"), objective("q2", "obligations")]})
        state = self.agent(model, FakeRetriever(retrieve)).invoke("Classification and separate obligations.")
        self.assertEqual(state["retrieval_round"], 1)
        self.assertEqual(state["retriever_calls"], 2)

    def test_correction_recovers_and_trace_keeps_old_query(self):
        retriever = FakeRetriever(lambda args: [chunk()] if "conformity" in args["sparse_query"] else [])
        result = self.agent(retriever=retriever).invoke("What assessment is required?", strategy="D")
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["rewrite_count"], 1)
        self.assertEqual(result["retrieval_round"], 2)
        self.assertEqual([batch["queries"]["sparse_query"] for batch in result["retrieved_chunks"]],
                         ["assessment q1", "conformity obligation"])
        self.assertEqual([e["coverage_assessments"][0]["coverage_status"] for e in result["execution_trace"]
                          if e["node"] == "coverage"], ["Missing", "Covered"])

    def test_corrective_retrieval_deduplicates_and_terminates(self):
        result = self.agent(retriever=FakeRetriever(lambda _: [])).invoke("What is the missing obligation?", strategy="D")
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertEqual(result["retriever_calls"], 2)
        self.assertEqual(result["rewrite_count"], 2)

    def test_total_retriever_budget_prevents_another_attempt(self):
        result = self.agent(retriever=FakeRetriever(lambda _: []),
                            config=AgentConfig(max_retriever_calls=1)).invoke("What does the Act require?")
        self.assertEqual(result["retriever_calls"], 1)
        self.assertEqual(result["rewrite_count"], 0)
        self.assertEqual(result["status"], "insufficient_evidence")

    def test_coverage_states_are_distinct(self):
        for label in ("Covered", "Partially Covered", "Missing", "Conflicting", "Unanswerable"):
            with self.subTest(label=label):
                model = MockModel(coverage=lambda data: {**MockModel().coverage(data), "coverage_status": label,
                                                          "missing_information": "" if label == "Covered" else "missing"})
                result = self.agent(model, config=AgentConfig(max_rewrites=0)).invoke("Which obligation applies?", strategy="C")
                self.assertEqual(result["coverage_assessments"][0]["coverage_status"], label)
                self.assertEqual(result["status"], "answered" if label == "Covered" else "insufficient_evidence")

    def test_unanswerable_skips_correction_and_answer_generation(self):
        model = MockModel(coverage=lambda data: {**MockModel().coverage(data), "coverage_status": "Unanswerable"})
        result = self.agent(model).invoke("What is the current EUR to USD conversion rate for an AI Act fine?")
        self.assertEqual(result["status"], "insufficient_evidence")
        self.assertEqual(model.inputs["rewrite"], [])
        self.assertEqual(model.inputs["generate"], [])

    def test_known_but_unretrieved_location_triggers_rewrite(self):
        first, required = chunk("a", article="6"), chunk("b", article="50", paragraph="4")
        retriever = FakeRetriever(lambda args: [required] if "conformity" in args["sparse_query"] else [first])
        model = MockModel(coverage=lambda data: {**MockModel().coverage(data),
                          "coverage_status": "Covered" if any(row["article"] == "50" for row in data["evidence"])
                          else "Unanswerable"})
        result = self.agent(model, retriever, store=MemoryStore([first, required])).invoke(
            "What does Article 50(4) require?", strategy="D")
        self.assertEqual(result["rewrite_count"], 1)
        self.assertEqual([row["coverage_assessments"][0]["coverage_status"] for row in result["execution_trace"]
                          if row["node"] == "coverage"], ["Missing", "Covered"])

    def test_existing_chunk_wrong_article_and_nonexistent_chunk_are_rejected(self):
        row = chunk()
        cite = {"chunk_id": "a", **{key: row[key] for key in COORDINATES}, "article": "999", "quote": row["text"]}
        claim = AnswerClaim(section="主要义务", kind="法规规定", text="提供者应进行评估。", subquery_ids=["q1"],
                            citations=[cite, {**cite, "chunk_id": "unknown"}])
        report, citations = verify_claims([claim], {"a"}, {"q1": "Which obligation applies?"}, MemoryStore([row]), None)
        self.assertTrue(citations[0]["citation_existence"])
        self.assertFalse(citations[0]["citation_correctness"])
        self.assertFalse(citations[1]["citation_existence"])
        self.assertFalse(citations[1]["retrieval_membership"])
        self.assertFalse(report["passed"])

    def test_unknown_excerpt_pointer_retries_then_refuses(self):
        def invalid(data):
            reply = MockModel().generate(data)
            reply["claims"][0]["citations"][0]["excerpt_id"] = "e999"
            return reply

        model = MockModel(generate=invalid)
        result = self.agent(model).invoke("Which obligation applies?")
        self.assertEqual(result["verification_result"]["error"]["type"], "UnknownEvidencePointer")
        self.assertEqual(result["generation_attempts"], 2)
        self.assertEqual(result["status"], "verification_failed")
        self.assertEqual(result["claims"], [])
        self.assertEqual(result["citations"], [])

    def test_excerpt_pointer_skips_standalone_paragraph_number(self):
        text = "1.\n\nProviders shall perform an assessment."
        self.assertEqual(source_excerpts(text), {"e1": "Providers shall perform an assessment."})

    def test_existing_real_but_unrelated_citation_rejected_and_retry_bounded(self):
        model = MockModel(verify=lambda _: {"supported": False, "reasoning": "The cited text addresses a different claim."})
        result = self.agent(model).invoke("What obligation applies?")
        self.assertEqual(result["status"], "verification_failed")
        self.assertEqual(len(model.inputs["verify"]), 2)
        item = result["verification_result"]["claims"][0]
        self.assertTrue(item["citations"][0]["citation_correctness"])
        self.assertFalse(item["evidence_support"])

    def test_invented_article_in_claim_is_rejected_even_when_citation_fields_match(self):
        def invalid(data):
            reply = MockModel().generate(data)
            reply["claims"][0]["text"] = "依据第 999 条，提供者应进行评估。"
            return reply

        model = MockModel(generate=invalid)
        result = self.agent(model).invoke("What obligation applies?")
        item = result["verification_result"]["claims"][0]
        self.assertEqual(item["unmatched_claim_locations"][0]["number"], "999")
        self.assertTrue(item["citations"][0]["citation_correctness"])
        self.assertEqual(result["status"], "verification_failed")
        self.assertEqual(model.inputs["verify"], [])

    def test_parenthesized_paragraph_requires_matching_article_and_paragraph(self):
        for label, valid in (("第6条第 (1) 款", True), ("第6条第（1c）款", False),
                             ("第3条第 (1) 款", False)):
            with self.subTest(label=label):
                def generate(data):
                    draft = MockModel().generate(data)
                    draft["claims"][0]["text"] = f"依据{label}，提供者应进行评估。"
                    return draft

                model = MockModel(generate=generate)
                result = self.agent(model).invoke("What obligation applies?")
                self.assertEqual(result["status"], "answered" if valid else "verification_failed")
                self.assertEqual(bool(model.inputs["verify"]), valid)
                if valid:
                    self.assertIn(label, result["answer"])

    def test_list_number_is_not_a_paragraph_coordinate(self):
        row = chunk(article="3", paragraph=None)
        row["text"] = "(1) A term means the following."

        def generate(data):
            draft = MockModel().generate(data)
            draft["claims"][0]["text"] = "依据第 3 条第 (1) 款，该术语定义如下。"
            return draft

        model = MockModel(generate=generate)
        result = self.agent(model, FakeRetriever(lambda _: [row]), store=MemoryStore([row])).invoke(
            "How is the term defined?")
        self.assertIn("citation_guidance", model.inputs["generate"][0])
        self.assertEqual(result["status"], "verification_failed")
        self.assertEqual(model.inputs["verify"], [])

    def test_extra_unsupported_claim_still_blocks_a_covered_answer(self):
        def generate(data):
            draft = MockModel().generate(data)
            draft["claims"].append({**draft["claims"][0], "text": "另有归档义务。"})
            return draft

        model = MockModel(generate=generate, verify=lambda data: {
            "supported": data["claim"] != "另有归档义务。", "reasoning": "checked", "scope_role": "direct",
        })
        result = self.agent(model).invoke("What obligation applies?")
        self.assertEqual(result["verification_result"]["missing_objectives"], [])
        self.assertEqual(result["status"], "verification_failed")
        self.assertEqual(result["claims"], [])

    def test_failed_first_verifier_retries_to_success(self):
        model = MockModel()
        model.overrides["verify"] = lambda _: {"supported": len(model.inputs["verify"]) == 2, "reasoning": "checked", "scope_role": "direct"}
        result = self.agent(model).invoke("What obligation applies?")
        self.assertEqual(result["generation_attempts"], 2)
        self.assertEqual(result["status"], "answered")
        self.assertFalse(model.inputs["generate"][1]["previous_verification"]["passed"])

    def test_rule_based_and_original_have_no_model_calls(self):
        question = "What is the classification threshold and when is an assessment required?"
        self.assertEqual(len(rule_plan(question, 4)), 2)
        self.assertEqual(len(rule_plan("What are the powers and responsibilities?", 4)), 1)
        for strategy, calls in (("A", 1), ("B", 2)):
            result = self.agent().invoke(question, strategy=strategy, retrieval_only=True)
            self.assertEqual(result["retriever_calls"], calls)
            self.assertEqual(result["llm_calls"], 0)

    def test_round_robin_and_article_cap_retain_multiple_paragraphs(self):
        rows = [chunk("a"), chunk("b", paragraph="2"), chunk("c", paragraph="3"), chunk("d", article="9")]
        batches = [{"subquery_id": "q1", "round": 1, "hits": [rows[0], rows[1], rows[2]]},
                   {"subquery_id": "q2", "round": 1, "hits": [rows[0], rows[3]]}]
        merged = round_robin(batches, [], article_cap=2, top_k=10)
        self.assertEqual([row["chunk_id"] for row in merged], ["a", "b", "d"])
        self.assertEqual(len(merged[0]["retrieval_sources"]), 2)
        self.assertEqual([row["paragraph"] for row in merged if row["article"] == "6"], ["1", "2"])

    def test_resolved_cross_references_only_and_reassessment(self):
        snapshot = active_snapshot()
        store = SnapshotEvidence(snapshot)
        rows = query(snapshot, language="en", article="6", paragraph="2")
        source = next(row for row in rows if "Annex III" in row["text"])
        source["rank"] = 1
        model = MockModel(understand=lambda data: {**MockModel().understand(data), "cross_reference": True})
        agent = self.agent(model, FakeRetriever(lambda _: [source]), AgentConfig(max_cross_chunks=2, max_cross_depth=1), store)
        result = agent.invoke("How does Article 6(2) refer to Annex III?", retrieval_only=True)
        known = {row["reference_id"]: row for sid in source["source_segment_ids"] for row in store.references[sid]}
        self.assertTrue(result["cross_reference_chunks"])
        for edge in result["cross_reference_chunks"]:
            ref = known[edge["reference_id"]]
            self.assertEqual(ref["resolution_status"], "resolved")
            self.assertEqual(ref["reference_type"], "internal")
            self.assertEqual(ref["target_node_id"], edge["target_node_id"])
            self.assertEqual(edge["source_chunk_id"], source["chunk_id"])
            self.assertEqual(edge["depth"], 1)
        self.assertTrue(any(edge["chunk"]["annex"] == "III" for edge in result["cross_reference_chunks"]))
        self.assertEqual(len(model.inputs["coverage"]), 2)
