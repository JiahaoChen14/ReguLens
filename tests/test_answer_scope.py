"""Question scope checks and read-only Dev projections. No model or scores."""
import json
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from test_agent import FakeRetriever, MemoryStore, MockModel, ReguLensAgent, chunk
from test_legal_conditions import TIMES, path, positive
from regulens.answer_scope import project_scope
from regulens.knowledge import active_snapshot, get_chunk


QUESTION = "What must operators do regarding records?"
PARTS = {"e1": "Operators shall:", "e2": "(a) keep records for three years;",
         "e3": "(b) appoint a representative."}


class ScopeTests(unittest.TestCase):
    def project(self, question, parts):
        row = dict(chunk(), text="\n\n".join(parts.values()))
        return project_scope(question, {"c1": row}, {"c1": parts})["c1"]

    def test_select_only_unambiguous_siblings_and_keep_children(self):
        self.assertEqual(list(self.project(QUESTION, PARTS)), ["e1", "e2"])
        nested = dict(PARTS, e2="(a) keep the following records:",
                      e3="(i) notices of changes;", e4="(ii) dates of changes;", e5=PARTS["e3"])
        self.assertEqual(list(self.project(QUESTION, nested)), ["e1", "e2", "e3", "e4"])
        for other in ("(b) publish records.", "(b) unless otherwise provided, appoint a representative.",
                      "(b) by way of derogation from point (a), appoint a representative."):
            parts = dict(PARTS, e3=other)
            self.assertEqual(self.project(QUESTION, parts), parts)
        for question in ("What must operators do regarding records and representation?",
                         "What must operators do regarding records? What else must they do?",
                         "List all duties regarding records.", "What must operators do?"):
            self.assertEqual(self.project(question, PARTS), PARTS)

    def test_independent_or_mixed_claim_routes_to_repair_without_retrieval(self):
        for role in ("independent", "mixed", "unclear", None):
            def generate(data):
                draft = MockModel().generate(data)
                if not data.get("repair"):
                    draft["claims"][0]["text"] += "另有归档义务。"
                else:
                    self.assertEqual(data["repair"][0]["kind"], "scope")
                return draft

            def verify(data):
                self.assertEqual(data["scope_question"], "Which assessment is required?")
                return dict(supported=True, reasoning="test",
                            scope_role=role if "归档" in data["claim"] else "direct")

            model = MockModel(verify=verify, generate=generate)
            agent = ReguLensAgent(FakeRetriever(lambda _: [chunk()]), model, evidence=MemoryStore([chunk()]))
            result = agent.invoke("Which assessment is required?", strategy="E")
            self.assertEqual(result["status"], "answered")
            self.assertNotIn("归档", result["answer"])
            self.assertEqual(result["retriever_calls"], 1)
            self.assertEqual(len(model.inputs["generate"]), 2)

    def test_necessary_qualification_cannot_replace_answer(self):
        model = MockModel(verify=lambda data: dict(supported=True, reasoning="test", scope_role="necessary"))
        agent = ReguLensAgent(FakeRetriever(lambda _: [chunk()]), model, evidence=MemoryStore([chunk()]))
        result = agent.invoke("Which assessment is required?", strategy="E")
        self.assertEqual(result["status"], "verification_failed")
        self.assertEqual(result["verification_result"]["missing_objectives"], ["q1"])
        retry = model.inputs["generate"][1]
        self.assertEqual(retry["repair"][0]["kind"], "missing_conclusion")
        self.assertEqual(retry["previous_verification"], {"passed": False})

    def test_missing_evidence_restores_covered_context_first(self):
        row = dict(chunk(), text="\n\n".join(PARTS.values()))
        def generate(data):
            draft = MockModel().generate(data)
            parts = data["evidence"][0]["excerpts"]
            self.assertEqual(list(parts), list(PARTS) if data.get("repair") else ["e1", "e2"])
            claim = draft["claims"][0]
            claim["text"] = "运营者须保留记录三年。" if data.get("repair") else "运营者须保留记录。"
            claim["citations"][0]["excerpt_id"] = "e2"
            return draft

        def verify(data):
            if "三年" in data["claim"]:
                return dict(supported=True, scope_role="direct", reasoning="test")
            return dict(supported=False, scope_role="direct", failure_kind="missing_evidence", reasoning="test")

        model = MockModel(generate=generate, verify=verify)
        agent = ReguLensAgent(FakeRetriever(lambda _: [row]), model, evidence=MemoryStore([row]))
        result = agent.invoke(QUESTION, strategy="E")
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["retriever_calls"], 1)
        self.assertEqual(len(model.inputs["generate"]), 2)


@unittest.skipUnless(all(path("s13", run).exists() for run in TIMES), "Dev traces not installed")
class ScopeHistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        snapshot = active_snapshot()
        store = SimpleNamespace(get_chunk=lambda cid: get_chunk(snapshot, cid))
        retriever = SimpleNamespace(config=SimpleNamespace(structural=SimpleNamespace(enabled=True)))
        cls.agent = ReguLensAgent(retriever, None, evidence=store)

    def state(self, case, run=TIMES[2]):
        return json.loads(path(case, run).read_text(encoding="utf8"))["agent"]

    def request(self, state):
        capture = {}
        with self.assertRaises(StopIteration):
            self.agent._generate(state, Mock(side_effect=StopIteration), observation=capture)
        return capture["request"]

    def test_sibling_duties_and_explicit_multi_part_request(self):
        for run in TIMES[2:]:
            for case, selected in (("s13", "e6"), ("x46", "e7")):
                state = self.state(case, run)
                request = self.request(state)
                row, = request["evidence"]
                self.assertEqual(list(row["excerpts"]), ["e1", selected])
                self.assertEqual(row["excerpts"][selected], state["claims"][0]["citations"][0]["quote"])
                self.assertEqual(request["objectives"][0]["question"], state["original_question"])
                self.assertNotIn("purpose", request["objectives"][0])
                state["original_question"] = "What must providers do regarding copyright and training data?"
                rows = self.request(state)["evidence"]
                self.assertTrue(any({"e6", "e7"} <= r["excerpts"].keys() for r in rows))

    def test_flash_and_new_pro_scope_preflight(self):
        # A veto means a citation must be rebound. It does not imply the whole
        # sentence was irrelevant (some drafts cite both a rule and a recital).
        for run, case, blocked in [
            (TIMES[3], "s13", [2, 3, 4]), (TIMES[2], "s13", [2, 3]),
            (TIMES[2], "x46", [2, 3]), (TIMES[2], "s05", [1, 2]), (TIMES[2], "s11", [1, 2]),
            (TIMES[2], "x80", [1]), (TIMES[2], "a08", [2]), (TIMES[2], "x03", [2]),
        ]:
            with self.subTest(run=run, case=case):
                state = self.state(case, run)
                spy = Mock(side_effect=positive)
                report = self.agent._check_draft(state, spy)["verification_result"]
                self.assertFalse(report["passed"])
                self.assertEqual([r["claim_index"] for r in report["claims"] if r["failure_kind"] == "scope"],
                                 blocked)
                self.assertEqual(spy.call_count, len(state["claims"]) - len(blocked))

    def test_scope_review_when_operative_evidence_remains_available(self):
        # Inject explicit role labels to exercise routing, not semantic accuracy.
        for case, index in (("s21", 1), ("s05", 2)):
            state = self.state(case)
            excess = state["claims"][index]["text"]
            seen = []
            def assess(stage, data, schema):
                self.assertEqual(data["scope_question"], state["original_question"])
                result = positive(stage, data, schema)
                if data["claim"] == excess:
                    result.scope_role = "independent"
                    seen.append(data["claim"])
                return result
            report = self.agent._check_draft(state, assess)["verification_result"]
            self.assertEqual(seen, [excess])
            self.assertEqual(report["claims"][index]["failure_kind"], "scope")
            self.assertFalse(report["passed"])
            if case == "s21":
                self.assertTrue(report["claims"][0]["evidence_support"])

    def test_preserve_conditions_and_split_exception(self):
        for case in ("x03", "a08", "x18", "x19"):
            state = self.state(case)
            if case == "x03":
                state["claims"] = state["claims"][:1]
            if case == "a08":
                state["claims"] = state["claims"][::2]
            def assess(stage, data, schema):
                result = positive(stage, data, schema)
                if "尽管" in data["claim"]:
                    result.scope_role = "necessary"
                return result
            report = self.agent._check_draft(state, assess)["verification_result"]
            self.assertTrue(report["passed"], case)
            if case == "a08":
                self.assertEqual([r["scope_role"] for r in report["claims"]], ["direct", "necessary"])
        for case in ("x03", "a08", "x18", "x19"):
            state = self.state(case, TIMES[3])
            result = self.agent._check_draft(state, positive)["verification_result"]
            self.assertEqual(result["passed"], case != "x03")
            if case == "x03":
                self.assertEqual(result["claims"][0]["failure_kind"], "missing_condition")
