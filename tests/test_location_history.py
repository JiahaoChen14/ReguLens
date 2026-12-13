"""Read-only location replay of all answerable Dev generation events, including retries."""
import json
from collections import Counter
from pathlib import Path
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from regulens.agent_schema import AnswerClaim
from regulens.agent_verifier import verify_claims
from regulens.knowledge import active_snapshot, get_chunk


RUNS = Path(__file__).resolve().parents[1] / "experiments/runs/dev"
DEV = "a05 a08 a09 a10 s02 s03 s04 s05 s08 s11 s13 s17 s21 x03 x12 x18 x19 x44 x46 x50 x52 x54 x65 x67 x68 x69 x78 x80".split()
TIMES = ("171252_807682", "175801_593305", "195319_133484", "202731_461216")


def observation(run, case):
    return RUNS / f"baseline_20261212_{run}/observations/{case}.json"


@unittest.skipUnless(all(observation(run, "x78").exists() for run in TIMES), "Dev traces not installed")
class HistoricalLocationTests(unittest.TestCase):
    def test_location_gate(self):
        snapshot = active_snapshot()
        store = SimpleNamespace(get_chunk=lambda cid: get_chunk(snapshot, cid))
        counts, blocked, assessed = Counter(), [], []
        substitutions = {
            "x78": ("第4款和第5款", "第4款和第7款"),
            "a09": ("第50条第2款", "第50条第3款"),
            "a10": ("第99条第4款", "第98条第4款"),
            "s21": ("第49条第2款", "第49条第3款"),
        }
        mutations = Counter()

        def assess(stage, payload, schema):
            # A spy only. Never infer a semantic pass or publish a draft.
            assessed.append(payload)
            return schema(supported=False, reasoning="offline", **(
                {"reference_use": "unclear"} if "cross_references" in payload else {}))

        for run in TIMES:
            for case in DEV:
                state = json.loads(observation(run, case).read_text(encoding="utf8"))["agent"]
                goals = {q["subquery_id"]: q["question"] for q in state["sub_queries"]}
                for event in state["execution_trace"]:
                    if event["node"] != "generate" or not event.get("claims"):
                        continue
                    generation = event["generation_input"]
                    sent = {generation["source_evidence"][row["chunk_id"]]["chunk_id"]: row["excerpts"].values()
                            for row in generation["request"]["evidence"]}
                    claims = [AnswerClaim(**{k: c[k] for k in AnswerClaim.model_fields}) for c in event["claims"]]
                    counts[run] += len(claims)
                    assessed.clear()
                    report, citations = verify_claims(claims, sent, goals, store, assess)
                    for c in citations:
                        self.assertIn(c["quote"], sent[c["chunk_id"]])
                        self.assertTrue(c["citation_correctness"] and c["quote_matches"])
                    for row in report["claims"]:
                        if row["unmatched_claim_locations"]:
                            blocked.append((run, case))
                    if run == TIMES[-1] and case == "x78":
                        self.assertEqual(len(assessed), 1)
                        refs = assessed[0]["cross_references"]
                        self.assertEqual([(r["article"], r["number"], r["citation_index"]) for r in refs],
                                         [(None, "5", 1), ("99", "4", 2), ("99", "5", 2)])
                        self.assertFalse(report["passed"])
                    if run == TIMES[-1] and case in substitutions:
                        before, after = substitutions[case]
                        self.assertIn(before, claims[0].text)
                        if case == "a09":
                            # The original exclusive rendering of "by" now fails
                            # before semantic review. Isolate the location mutation.
                            self.assertFalse(assessed)
                            self.assertIn("不迟于", report["claims"][0]["reasoning"])
                            text = claims[0].text.replace("在2026年12月2日之前", "不迟于2026年12月2日")
                            claims[0] = claims[0].model_copy(update={"text": text})
                            verify_claims(claims, sent, goals, store, assess)
                        self.assertEqual(len(assessed), 1)
                        altered = claims[0].model_copy(update={"text": claims[0].text.replace(before, after)})
                        assessed.clear()
                        rejected, _ = verify_claims([altered], sent, goals, store, assess)
                        self.assertTrue(rejected["claims"][0]["unmatched_claim_locations"])
                        self.assertFalse(assessed)
                        mutations[case] += 1
        self.assertEqual(mutations, dict(x78=2, a09=1, a10=1, s21=1))
        self.assertEqual(list(counts.values()), [51, 41, 51, 32])
        self.assertEqual(blocked, [(TIMES[1], "x50")])
