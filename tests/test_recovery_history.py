"""Optional, read-only Dev trace replay. Never regenerate, rescore or write a run."""
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from test_agent import ReguLensAgent
from regulens.knowledge import active_snapshot, get_chunk


RUNS = Path(__file__).resolve().parents[1] / "experiments" / "runs" / "dev"
DEV = {
    "baseline_20261212_175801_593305": "a09 a10 s08 s13 s21 x03 x44 x67 x68 x78",
    "baseline_20261212_171252_807682": "a10 s08 s13 s21 u05 x03 x78",
}


class RequestCaptured(Exception):
    pass


@unittest.skipUnless(all((RUNS / run / "observations").is_dir() for run in DEV), "Dev traces not installed")
class HistoricalRecoveryTests(unittest.TestCase):
    def test_retry_inputs_from_archived_first_failures(self):
        snapshot = active_snapshot()
        store = SimpleNamespace(get_chunk=lambda cid: get_chunk(snapshot, cid))
        retriever = SimpleNamespace(config=SimpleNamespace(structural=SimpleNamespace(enabled=True)))
        agent = ReguLensAgent(retriever, None, evidence=store)
        restored = []
        for run, cases in DEV.items():
            for case in cases.split():
                with self.subTest(run=run, case=case):
                    path = RUNS / run / "observations" / f"{case}.json"
                    state = json.loads(path.read_text(encoding="utf-8"))["agent"]
                    trace = state["execution_trace"]
                    first, second = [i for i, e in enumerate(trace) if e["node"] == "generate"]
                    self.assertEqual(second, first + 2)
                    old = trace[first]["generation_input"]["request"]["evidence"]
                    self.assertEqual(old, trace[second]["generation_input"]["request"]["evidence"])
                    report = trace[first + 1]["verification_result"]
                    self.assertFalse(report["passed"])
                    # These traces have no intervening retrieval or selection changes.
                    state.update(claims=trace[first]["claims"], generation_attempts=1,
                                 verification_result={}, status="running", execution_trace=trace[:first + 1])
                    agent._check_draft = Mock(return_value={"verification_result": report})
                    state.update(agent._verify(state, None))
                    captured = {}
                    with self.assertRaises(RequestCaptured):
                        agent._generate(state, Mock(side_effect=RequestCaptured), observation=captured)
                    request = captured["request"]
                    self.assertTrue(request["repair"])
                    if state["recovery"]["action"] == "restore":
                        restored.append(case)
                        self.assertGreater(len(request["evidence"]), len(old))
                    else:
                        self.assertEqual(state["recovery"]["action"], "repair")
                        if case == "s13":
                            selected, = request["evidence"]
                            original = next(row for row in old if row["chunk_id"] == selected["chunk_id"])
                            self.assertEqual(selected["excerpts"], {k: original["excerpts"][k] for k in ("e1", "e6")})
                        else:
                            self.assertEqual(request["evidence"], old)
                    if case == "x03":
                        self.assertEqual(request["repair"][0]["kind"], "cross_reference")
                        self.assertEqual(trace[first]["claims"], trace[second]["claims"])
                        self.assertEqual(request["repair"][0]["locations"][0]["point"], "b")
        self.assertCountEqual(restored, ["a09", "a10", "s08", "x44", "x68"])
