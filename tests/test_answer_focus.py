"""Read-only Dev replay of historical coverage decisions and published drafts."""
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from test_agent import ReguLensAgent
from regulens.answer_focus import asks_fee_amount, focus_excerpts, missing_points, payer_only
from regulens.agent_schema import EvidenceSupport
from regulens.knowledge import active_snapshot, get_chunk


RUNS = Path(__file__).resolve().parents[1] / "experiments/runs/dev"
DEV = ["baseline_20261212_171252_807682", "baseline_20261212_175801_593305"]


class AnswerFocusTests(unittest.TestCase):
    def test_amount_is_not_liability(self):
        self.assertTrue(asks_fee_amount("合格评定收费多少？"))
        self.assertTrue(asks_fee_amount("How much does the assessment cost?"))
        self.assertFalse(asks_fee_amount("Who pays the fee?"))
        self.assertFalse(asks_fee_amount("合格评定费用由谁承担？"))
        self.assertTrue(payer_only(["The costs shall be borne by the provider under Article 8."]))
        self.assertFalse(payer_only(["The fee paid by the provider is EUR 100."]))
        self.assertFalse(payer_only(["The fee is calculated per hour and paid by the applicant."]))

    def test_point_range_requires_each_label_in_same_provision(self):
        def cite(text, paragraph="1"):
            return SimpleNamespace(quote=text, celex="reg", document_version="v", article="8",
                                   paragraph=paragraph, annex=None, recital=None)

        intro = cite("The authority may impose a fine if:")
        text = "该处罚适用于（a）至（c）项。"
        self.assertFalse(missing_points("罚款上限为年营业额的 2%。", [intro]))
        self.assertTrue(missing_points(text, [intro]))
        points = [cite("(a) first"), cite("(c) last")]
        self.assertTrue(missing_points(text, points))
        self.assertTrue(missing_points(text, [*points, cite("(b) unrelated", "2")]))
        self.assertFalse(missing_points(text, [intro, *points, cite("(b) middle")]))

    def test_keep_explicit_requests_and_limitations(self):
        parts = {"e1": "Fines not exceeding EUR 100 for:", "e2": "(a) breach of duties",
                 "e3": "(b) except where the lower cap applies."}
        self.assertEqual(list(focus_excerpts("最高罚款是多少？", parts)), ["e1", "e3"])
        self.assertEqual(focus_excerpts("What is the maximum fine and which violations trigger it?", parts), parts)
        self.assertEqual(focus_excerpts("What is the maximum fine under point (a)?", parts), parts)


@unittest.skipUnless(all((RUNS / run / "observations").is_dir() for run in DEV), "Dev traces not installed")
class HistoricalAnswerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        snapshot = active_snapshot()
        config = SimpleNamespace(structural=SimpleNamespace(enabled=True))
        cls.agent = ReguLensAgent(SimpleNamespace(config=config), None,
                                 evidence=SimpleNamespace(get_chunk=lambda cid: get_chunk(snapshot, cid)))

    def state(self, run, case):
        path = RUNS / run / "observations" / f"{case}.json"
        return json.loads(path.read_text(encoding="utf8"))["agent"]

    def test_fee_coverage_and_final_response(self):
        for run in DEV:
            with self.subTest(run=run):
                s = self.state(run, "u03")
                old = s["coverage_assessments"][0]
                self.assertEqual(old["coverage_status"], "Covered")
                s.update(generation_attempts=0, verification_result={}, work=["q1"], status="running")

                def replay(node, data, schema):
                    self.assertEqual(data["evidence"][0]["article"], "75")
                    return schema(**{**old, "supporting_chunk_ids": ["c1"]})

                s.update(self.agent._coverage(s, replay))
                self.assertEqual(self.agent._route(s), "finalize")
                result = self.agent._finalize(s, None)
                self.assertEqual(result["status"], "insufficient_evidence")
                self.assertIn("无法确定具体收费金额", result["answer"])

    def test_old_drafts_and_complete_controls(self):
        for run in DEV:
            for case in ("u03", "x18", "x19", "x50"):
                with self.subTest(run=run, case=case):
                    s = self.state(run, case)
                    assess = Mock(return_value=EvidenceSupport(supported=True, scope_role="direct", reasoning="Accepted by old verifier"))
                    result = self.agent._check_draft(s, assess)["verification_result"]
                    good = (case == "x19" and run == DEV[1]) or (case == "x50" and run == DEV[0])
                    self.assertEqual(result["passed"], good, result)
                    self.assertEqual(assess.call_count, int(good))
                    if not good:
                        kind = {"u03": "missing_evidence", "x50": "binding"}.get(case, "missing_condition")
                        self.assertEqual(result["claims"][0]["failure_kind"], kind)

    def test_generator_uses_complete_operating_rule_without_adjacent_material(self):
        for case in ("x18", "x19", "x50"):
            with self.subTest(case=case):
                state = self.state(DEV[0], case)
                state.update(generation_attempts=0, claims=[], verification_result={})
                capture = {}
                with self.assertRaises(StopIteration):
                    self.agent._generate(state, Mock(side_effect=StopIteration), observation=capture)
                request = capture["request"]
                parts = request["evidence"][0]["excerpts"]
                old = next(e["generation_input"]["request"] for e in state["execution_trace"]
                           if e["node"] == "generate")["evidence"][0]["excerpts"]
                self.assertEqual(parts["e1"], old["e1"])
                if case == "x50":
                    self.assertEqual(list(parts), ["e1"])
                    self.assertIn("whichever is higher", parts["e1"])
                else:
                    self.assertEqual(len(parts), 1)
                    self.assertIn("部署者" if case == "x18" else "提供者", request["material_conditions"])
                    self.assertIn("unless provided otherwise", parts["e1"])
