"""Read-only Dev replay. Positive spies exercise gates, never score semantic accuracy."""
import json
import unittest
from unittest.mock import Mock

from test_location_history import RUNS
from test_legal_conditions import positive
from regulens.agent_retrieval import SnapshotEvidence
from regulens.agent_schema import AnswerClaim, Citation
from regulens.agent_verifier import COORDINATES, verify_claims
from regulens.knowledge import active_snapshot


TIMES = ("143008_699793", "143435_659994", "151456_183454", "151931_143908")
CASES = "a09 a10 s08 s21 x03 x44 x67 x78".split()


def observation(time, case):
    return RUNS / f"baseline_20261213_{time}/observations/{case}.json"


def drafts(time, case):
    state = json.loads(observation(time, case).read_text(encoding="utf8"))["agent"]
    question = state["original_question"]
    goals = {q["subquery_id"]: question if len(state["sub_queries"]) == 1 else q["question"]
             for q in state["sub_queries"]}
    for event in state["execution_trace"]:
        if event["node"] == "generate" and event.get("claims"):
            data = event["generation_input"]
            sent = {data["source_evidence"][r["chunk_id"]]["chunk_id"]: r["excerpts"].values()
                    for r in data["request"]["evidence"]}
            claims = [AnswerClaim(**{k: c[k] for k in AnswerClaim.model_fields}) for c in event["claims"]]
            yield question, goals, sent, claims


@unittest.skipUnless(all(observation(t, c).exists() for t in TIMES for c in CASES), "Dev traces not installed")
class VerifierReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.store = SnapshotEvidence(active_snapshot())

    def test_all_attempts(self):
        attempts = calls = 0
        for time in TIMES:
            for case in CASES:
                for question, goals, sent, claims in drafts(time, case):
                    with self.subTest(time=time, case=case):
                        attempts += 1
                        spy = Mock(side_effect=positive)
                        result, citations = verify_claims(claims, sent, goals, self.store, spy,
                                                          original_question=question)
                        calls += spy.call_count
                        for c in citations:
                            self.assertIn(c["quote"], sent[c["chunk_id"]])
                        self.assertTrue(result["passed"], result["claims"][0]["reasoning"])
                        if case == "s08":
                            self.assertNotIn("condition_sources", spy.call_args.args[1])
                            self.assertEqual(result["claims"][0]["not_applicable_conditions"][0]["relation"],
                                             "alternative_definition")
        self.assertEqual((attempts, calls), (36, 45))

    def test_report_mutations(self):
        question, goals, sent, (claim,) = next(drafts(TIMES[-1], "s08"))
        for before, after in [("立即", ""), ("两天", "三天"), ("提供者或", ""),
                              ("（如适用）", ""), ("部署者", ""), ("知悉", "发生"),
                              ("题述情形", "第3条第(49)项(b)点定义的广泛侵权")]:
            with self.subTest(before=before):
                self.assertIn(before, claim.text)
                altered = claim.model_copy(update={"text": claim.text.replace(before, after)})
                spy = Mock(side_effect=positive)
                result, _ = verify_claims([altered], sent, goals, self.store, spy, original_question=question)
                spy.assert_not_called()
                self.assertFalse(result["passed"])
                self.assertEqual(result["claims"][0]["condition_issue"],
                                 "misassigned" if before == "题述情形" else "omitted")

    def test_exception_and_contrast_have_different_scope(self):
        question, goals, sent, claims = next(drafts(TIMES[1], "a08"))
        spy = Mock(side_effect=positive)
        report, _ = verify_claims(claims, sent, goals, self.store, spy, original_question=question)
        self.assertTrue(report["passed"])
        self.assertEqual(spy.call_args.args[1]["scope_check"]["base_quote"], claims[0].citations[0].quote)
        spy.reset_mock()
        verify_claims(claims[1:], sent, goals, self.store, spy, original_question=question)
        self.assertNotIn("scope_check", spy.call_args.args[1])

        question, goals, sent, claims = next(drafts(TIMES[0], "s17"))
        report, _ = verify_claims(claims, sent, goals, self.store, positive, original_question=question)
        contrast = report["claims"][1]
        self.assertFalse(contrast["unmatched_claim_locations"])
        self.assertEqual(contrast["failure_kind"], "scope")
        wrong = claims[1].model_copy(update={"text": claims[1].text.replace("第4款", "第7款")})
        report, _ = verify_claims([wrong], sent, goals, self.store, positive, original_question=question)
        self.assertTrue(report["claims"][0]["unmatched_claim_locations"])
        # This comparison also cites and applies the actual SME exception.
        question, goals, sent, claims = next(drafts(TIMES[2], "s17"))
        report, _ = verify_claims(claims, sent, goals, self.store, positive, original_question=question)
        self.assertTrue(report["passed"])

    def test_added_duty_cannot_hide_after_a_supported_trigger(self):
        question, goals, sent, (claim,) = next(drafts(TIMES[-1], "x44"))
        for addition in ("第51条第1款(a)项另要求提供者每月提交审计报告。",
                         "Article 51(1)(a) requires monthly audit reports."):
            altered = claim.model_copy(update={"text": claim.text + addition})
            report, _ = verify_claims([altered], sent, goals, self.store, positive, original_question=question)
            self.assertFalse(report["passed"])
            self.assertEqual(report["claims"][0]["reference_use"], "independent_assertion")

    def test_snapshot_supplement_is_quote_bound(self):
        row, = self.store.locations["paragraph", "12", "2"]
        def check(text, quote, use="relation_only"):
            cite = Citation(**{k: row[k] for k in (*COORDINATES, "chunk_id")}, quote=quote)
            claim = AnswerClaim(section="主要义务", kind="法规规定", text=text,
                                citations=[cite], subquery_ids=["q"])
            def assess(stage, data, schema):
                reply = positive(stage, data, schema)
                reply.reference_use = use
                return reply
            report, _ = verify_claims([claim], {cite.chunk_id}, {"q": "Which provisions?"}, self.store, assess)
            return report["claims"][0]

        quote = row["text"]
        relation = check("例外涉及第50条。", quote)
        self.assertTrue(relation["evidence_support"])
        self.assertTrue(relation["cross_references"][0]["reference_id"])
        for target in ("第51条", "第50条第2款", "Article 50 of Directive (EU) 2019/790"):
            self.assertEqual(check(target, quote)["location_issue"], "wrong_reference_target")
        self.assertFalse(check("第50条", quote.split(" or 50")[0])["evidence_support"])
        self.assertFalse(check("第50条要求加水印。", quote, "independent_assertion")["evidence_support"])
        self.assertFalse(list(self.store.quoted_references(dict(row, chunk_id="unrelated"), quote)))
        source, = self.store.locations["paragraph", "5", "75c"]
        self.assertTrue(any(ref.article == "75c" and ref.paragraph == "1"
                            for ref, _ in self.store.quoted_references(source, source["text"])))
