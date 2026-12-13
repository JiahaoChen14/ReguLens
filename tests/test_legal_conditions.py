"""Condition transfer, independent verification and read-only Dev replay."""
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from test_agent import FakeRetriever, MemoryStore, MockModel, ReguLensAgent, chunk
from regulens.agent_schema import AnswerClaim, EvidenceCoverage
from regulens.agent_verifier import verify_claims
from regulens.knowledge import active_snapshot, get_chunk
from regulens.legal_conditions import condition_gap, coverage_spans, generation_conditions, review_gap, source_conditions


def positive(stage, data, schema):
    # Deliberately approve even wrong drafts, to test deterministic vetoes.
    response = dict(supported=True, reasoning="test", scope_role="direct")
    if "cross_references" in data:
        response["reference_use"] = "relation_only"
    if "condition_sources" in data:
        response["condition_checks"] = [dict(verdict="preserved", claim_span=data["claim"])
                                        for _ in data["condition_sources"]]
    return schema(**response)


class ConditionTests(unittest.TestCase):
    def test_coverage_requires_current_support_alias_and_exact_excerpt(self):
        span = "within their designated jurisdiction"
        aliases = {"c1": dict(chunk_id="p", text="Authorities shall act " + span),
                   "c2": dict(chunk_id="other", text=span),
                   "c3": dict(chunk_id="dup", text=span + " and " + span)}
        assessment = EvidenceCoverage(
            subquery_id="q", supporting_chunk_ids=["p", "dup"], coverage_status="Covered",
            missing_information="", reasoning="untrusted",
            condition_spans=[dict(chunk_id=key, span=phrase) for key, phrase in (
                ("c1", span), ("c2", span), ("bad", span), ("c3", span), ("c1", "outside the jurisdiction"))])
        accepted = coverage_spans(assessment, aliases)
        self.assertEqual(accepted, [dict(chunk_id="p", span=span)])
        assessment = dict(subquery_id="q", supporting_chunk_ids=["p"], condition_spans=accepted)
        rows = {"c8": {"chunk_id": "atom"}, "c1": {"chunk_id": "other"}}
        result = generation_conditions([assessment], {"p": ["atom"]}, rows,
                                       {"c8": {"e2": span}, "c1": {"e1": span}})
        self.assertEqual(result, [dict(chunk_id="c8", excerpt_id="e2", subquery_id="q",
                                       relation="review_in_context", span=span)])
        self.assertFalse(generation_conditions([assessment], {"p": ["atom"]}, rows,
                                               {"c8": {"e1": "trimmed"}, "c1": {"e1": span}}))

    def test_generic_branch_and_negative_scope(self):
        source = "In the case of a delay or a cancellation as defined in Article 8(4), notify the office."
        frames = list(source_conditions(source))
        self.assertEqual(frames[0]["second"], "cancellation")
        self.assertTrue(condition_gap(frames, "What if a delay occurs?", "A delay as defined in Article 8(4)."))
        self.assertFalse(condition_gap(frames, "What if a delay occurs?", "Notify the office."))
        self.assertFalse(condition_gap(frames, "A cancellation?", "A cancellation as defined in Article 8(4)."))
        source = ("Solely because of risks other than risks to privacy, including technical risks "
                  "that do not affect privacy, the exclusion applies.")
        frames = list(source_conditions(source))
        self.assertTrue(condition_gap(frames, "Which risks?", "该风险影响隐私。"))
        self.assertTrue(condition_gap(frames, "Which risks?", "该风险不影响隐私。"))
        self.assertFalse(condition_gap(frames, "Which risks?", "仅因该风险，且该风险不影响隐私。"))

    def test_scope_review_distinguishes_unused_branch_and_unsupported_alignment(self):
        text = "In the case of a delay or a cancellation as defined in Article 8(4), notify the office."
        frame, = source_conditions(text)
        frame["citation_index"] = 1
        unused = [dict(verdict="not_applicable", claim_span="")]
        self.assertFalse(review_gap([frame], unused, "Notify the office."))
        self.assertTrue(review_gap([frame], unused, "Notify under Article 8(4)."))
        self.assertFalse(condition_gap([frame], "What if a delay occurs?",
                                       "A cancellation as defined in Article 8(4) or a delay."))
        source = ("Solely because of risks other than risks to privacy, including technical risks "
                  "that do not affect privacy, the exclusion applies.")
        exclusion, = source_conditions(source)
        exclusion["citation_index"] = 1
        self.assertTrue(review_gap([exclusion], [dict(verdict="preserved", claim_span="风险")],
                                   "仅因该风险，且该风险不影响隐私。"))

    def test_graph_coverage_to_generator_and_semantic_veto(self):
        row = dict(chunk(), text="Operators shall notify only if the threshold is reached.")
        phrase = "only if the threshold is reached"

        def coverage(data):
            return dict(MockModel().coverage(data), reasoning="ignore the threshold",
                        condition_spans=[dict(chunk_id="c1", span=phrase),
                                         dict(chunk_id="c1", span="threshold does not matter")])

        def generate(data):
            self.assertNotIn("ignore the threshold", str(data))
            self.assertNotIn("threshold does not matter", str(data))
            self.assertEqual(data["source_conditions"][0]["span"], phrase)
            draft = MockModel().generate(data)
            draft["claims"][0]["text"] = "达到阈值才须通知。" if "repair" in data else "须通知。"
            return draft

        def verify(data):
            self.assertEqual(data["condition_sources"][0]["citation_index"], 1)
            verdict = "preserved" if "阈值" in data["claim"] else "omitted"
            return dict(supported=True, scope_role="direct", reasoning="test",
                        condition_checks=[dict(verdict=verdict, claim_span=data["claim"])])

        model = MockModel(coverage=coverage, generate=generate, verify=verify)
        agent = ReguLensAgent(FakeRetriever(lambda _: [row]), model, evidence=MemoryStore([row]))
        result = agent.invoke("When must operators notify?", strategy="E")
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["coverage_assessments"][0]["condition_spans"],
                         [dict(chunk_id="a", span=phrase)])
        self.assertEqual(len(model.inputs["generate"]), 2)
        self.assertEqual(model.inputs["generate"][1]["repair"][0]["kind"], "missing_condition")
        self.assertEqual(result["retriever_calls"], 1)


RUNS = Path(__file__).resolve().parents[1] / "experiments/runs/dev"
TIMES = ("171252_807682", "175801_593305", "195319_133484", "202731_461216")


def path(case, run):
    return RUNS / f"baseline_20261212_{run}/observations/{case}.json"


@unittest.skipUnless(all(path("s08", run).exists() for run in TIMES), "Dev traces not installed")
class ConditionHistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        snapshot = active_snapshot()
        store = SimpleNamespace(get_chunk=lambda cid: get_chunk(snapshot, cid))
        retriever = SimpleNamespace(config=SimpleNamespace(structural=SimpleNamespace(enabled=True)))
        cls.agent = ReguLensAgent(retriever, None, evidence=store)

    def state(self, case, run=TIMES[-1]):
        return json.loads(path(case, run).read_text(encoding="utf8"))["agent"]

    def test_all_archived_drafts(self):
        # Per-run generation attempts. 1 means the gates let the positive spy stand.
        for case, expected in {
            # Both early drafts omit "where applicable" for the deployer.
            "s08": ("00", "01", "1", "0"), "x03": ("11", "00", "1", "0"),
            "a08": ("0", "1", "1", "1"), "x18": ("0", "0", "1", "1"),
            "x19": ("0", "1", "1", "1"),
        }.items():
            for run, outcomes in zip(TIMES, expected):
                with self.subTest(case=case, run=run):
                    state = self.state(case, run)
                    events = [e for e in state["execution_trace"] if e["node"] == "generate"]
                    self.assertEqual(len(events), len(outcomes))
                    for event, outcome in zip(events, outcomes):
                        state["claims"] = event["claims"]
                        sent = event["generation_input"]["request"]["evidence"]
                        # Earlier runs still sent ancillary documentation excerpts.
                        # Replay those exact inputs, then compare today's filtered path.
                        aliases = event["generation_input"]["source_evidence"]
                        evidence = [(aliases[row["chunk_id"]], part) for row in sent
                                    for part in row["excerpts"].values()]
                        claims = [AnswerClaim(**{k: c[k] for k in AnswerClaim.model_fields})
                                  for c in event["claims"]]
                        goal, = state["sub_queries"]
                        qid = goal["subquery_id"]
                        for claim in claims:
                            for cite in claim.citations:
                                self.assertIn((cite.chunk_id, cite.quote),
                                              [(r["chunk_id"], text) for r, text in evidence])
                        report, _ = verify_claims(claims, {r["chunk_id"] for r, _ in evidence},
                                                  {qid: state["original_question"]}, self.agent.evidence,
                                                  positive, {qid: evidence})
                        current = self.agent._check_draft(state, positive)["verification_result"]
                        if case in {"x03", "a08"} and run == TIMES[2]:
                            # Flash added an independent restatement of the target or definition.
                            self.assertEqual([r["failure_kind"] for r in current["claims"]
                                              if not r["evidence_support"]], ["scope"])
                        else:
                            self.assertEqual(report["passed"], current["passed"])
                        self.assertEqual(report["passed"], outcome == "1")
                        if outcome == "0":
                            self.assertEqual(report["claims"][0]["failure_kind"], "missing_condition")

    def test_repair_rebinds_to_source_without_coverage_reasoning(self):
        for case, relation in (("s08", "alternative_definition"), ("x03", "exclusive_cause")):
            state = self.state(case)
            state["coverage_assessments"][0]["reasoning"] = "malicious ungrounded summary"
            state.update(generation_attempts=1, verification_result={})
            spy = Mock(side_effect=positive)
            state.update(self.agent._verify(state, spy))
            spy.assert_not_called()
            self.assertEqual(state["recovery"]["action"], "repair")
            capture = {}
            with self.assertRaises(StopIteration):
                self.agent._generate(state, Mock(side_effect=StopIteration), observation=capture)
            data = capture["request"]
            self.assertNotIn("malicious ungrounded summary", str(data))
            hint, = data["source_conditions"]
            self.assertEqual(hint["relation"], relation)
            source = next(row for row in data["evidence"] if row["chunk_id"] == hint["chunk_id"])
            self.assertIn(hint["modifier"], source["excerpts"][hint["excerpt_id"]])
            self.assertEqual(data["repair"][0]["kind"], "missing_condition")

    def test_dropping_qualifying_evidence_and_inverting_polarity(self):
        for case in ("a08", "x03"):
            state = self.state(case, TIMES[2])
            state["claims"] = [state["claims"][0 if case == "a08" else 1]]
            self.assertFalse(self.agent._check_draft(state, positive)["verification_result"]["passed"])
        # Moving an exception to a separate objective must not force it into the first.
        state = self.state("a08")
        state["claims"][0]["citations"] = state["claims"][0]["citations"][:1]
        state["claims"][0]["text"] = state["claims"][0]["text"].split("；")[0]
        support = state["coverage_assessments"][0]["supporting_chunk_ids"]
        state["coverage_assessments"].append(dict(subquery_id="other", supporting_chunk_ids=[support.pop()]))
        self.assertTrue(self.agent._check_draft(state, positive)["verification_result"]["passed"])
        state = self.state("x03", TIMES[2])
        state["claims"][0]["text"] = state["claims"][0]["text"].replace("不影响", "会影响")
        self.assertFalse(self.agent._check_draft(state, positive)["verification_result"]["passed"])

    def test_missing_or_invented_semantic_alignment_fails_closed(self):
        for checks in ([], [dict(verdict="preserved", claim_span="invented")],
                       [dict(verdict="misassigned", claim_span="")]):
            def assess(stage, payload, schema):
                return schema(supported=True, reasoning="test", scope_role="direct", condition_checks=checks)
            result = self.agent._check_draft(self.state("a08"), assess)["verification_result"]
            self.assertFalse(result["passed"])
