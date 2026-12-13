"""Regression checks for the original QA release and offline evaluation."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from contextlib import closing, contextmanager
import os
import httpx
from xml.etree import ElementTree as ET

from evaluation.baseline import select, stage10_c
from evaluation import baseline
from regulens.agent_schema import EvidenceSupport
from evaluation.baseline_score import aggregate, facts, judge_case, refusal_label
from evaluation.benchmark import load_cases, AUDIT, EXTERNAL, DATA
from regulens.external_benchmark import read_jsonl
from regulens.legal_structure import FormexTree
from regulens.retrieval_config import load_retrieval_config
from regulens.retrieval_data import Corpus


@contextmanager
def temporary_key(value):
    # patch.dict(os.environ) drops unrelated empty variables on Windows.
    old = os.environ.get("DEEPSEEK_API_KEY")
    try:
        os.environ["DEEPSEEK_API_KEY"] = value
        yield
    finally:
        if old is None:
            os.environ.pop("DEEPSEEK_API_KEY", None)
        else:
            os.environ["DEEPSEEK_API_KEY"] = old


class DeepSeekTests(unittest.TestCase):
    def test_key_precedence(self):
        with TemporaryDirectory() as tmp, patch.object(baseline, "ROOT", Path(tmp)), temporary_key(""):
            self.assertEqual(baseline.deepseek_key(), "")
            Path(tmp, ".env.example").write_text("DEEPSEEK_API_KEY='example'", encoding="utf-8-sig")
            self.assertEqual(baseline.deepseek_key(), "")
            Path(tmp, ".env").write_text("DEEPSEEK_API_KEY=local", encoding="utf8")
            self.assertEqual(baseline.deepseek_key(), "local")
            with temporary_key("process"):
                self.assertEqual(baseline.deepseek_key(), "process")

    def test_json_and_auth(self):
        with closing(baseline.ObservedModel("deepseek", baseline.DEEPSEEK_URL, "deepseek-v4-pro", "fake")) as model:
            def respond(request):
                self.assertEqual(str(request.url), "https://api.deepseek.com/chat/completions")
                self.assertEqual(request.headers["Authorization"], "Bearer fake")
                body = json.loads(request.content)
                self.assertEqual(body["thinking"]["type"], "disabled")
                self.assertEqual(body["response_format"]["type"], "json_object")
                self.assertIn("EvidenceSupport", body["messages"][0]["content"])
                return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}],
                                                 "usage": {"prompt_tokens": 20, "completion_tokens": 4}})
            model.client.close()
            model.client = httpx.Client(transport=httpx.MockTransport(respond), headers=model.client.headers)
            reply = model.complete("verify", "test", {}, EvidenceSupport)
            self.assertEqual((reply.input_tokens, reply.output_tokens), (20, 4))

    def test_locked_pro_and_missing_key(self):
        cases = [SimpleNamespace(split="test", question_id=k) for k in ("one", "two")]
        with patch.object(baseline, "load_cases", return_value=cases):
            with self.assertRaisesRegex(ValueError, "complete frozen split"):
                baseline.capture(None, cases[:1], None, {}, deepseek="deepseek-v4-pro")
            with patch.object(baseline, "stage10_c", side_effect=RuntimeError("accepted")):
                with self.assertRaisesRegex(RuntimeError, "accepted"):
                    baseline.capture(None, cases, None, {}, config=load_retrieval_config(), deepseek="deepseek-flash")
            with patch.object(baseline, "stage10_c", side_effect=RuntimeError("accepted")):
                with self.assertRaisesRegex(RuntimeError, "accepted"):
                    baseline.capture(None, cases, None, {}, deepseek="deepseek-v4-pro")
        with self.assertRaisesRegex(ValueError, "DEEPSEEK_API_KEY"):
            baseline.ObservedModel("deepseek", baseline.DEEPSEEK_URL, "deepseek-v4-pro")

    def test_manifest_without_ollama(self):
        corpus = SimpleNamespace(path=Path("."))
        with (TemporaryDirectory() as tmp, temporary_key("secret-value"),
              patch.object(baseline, "installed", side_effect=AssertionError),
              patch.object(baseline, "Retriever") as retriever, patch.object(baseline, "SnapshotEvidence"),
              patch.object(baseline, "ReguLensAgent"),
              patch.object(baseline, "provenance", return_value={"agent_model": {}, "agent": {}}),
              patch.object(baseline, "observe", return_value={"errors": {}})):
            retriever.return_value.__enter__.return_value.corpus = corpus
            folder = Path(tmp) / "run"
            baseline.capture(folder, [SimpleNamespace(split="dev", question_id="a05")], corpus, {},
                             deepseek="deepseek-v4-pro")
            raw = (folder / "manifest.json").read_text(encoding="utf8")
            self.assertNotIn("secret-value", raw)
            self.assertNotIn("ollama", json.loads(raw))
            self.assertEqual(json.loads(raw)["model_options"]["max_tokens"], 2048)


class BaselineTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chunks = {c["chunk_id"]: c for c in Corpus.active().chunks()}
        cls.cases = load_cases(cls.chunks)
        cls.by_id = {q.question_id: q for q in cls.cases}

    def test_original_answers_and_isolation(self):
        originals = {r["id"]: r for f in (EXTERNAL / "eu_ai_act_qa_original").glob("qa_*.jsonl")
                     for r in read_jsonl(f)}
        old = {r["upstream_question_id"]: r["split"] for r in read_jsonl(DATA / "agent_quality_v1.jsonl")}
        self.assertEqual(len(select(self.cases, "dev", [])), 34)
        self.assertEqual(len(select(self.cases, "test", [])), 30)
        for q in self.cases:
            raw = originals[q.question_id]
            self.assertEqual((q.question, q.reference, q.gold_refs),
                             (raw["question"], raw["reference"], raw["gold_refs"]))
            self.assertEqual(q.split, old.get(q.question_id, q.split))
        self.assertFalse(self.by_id.keys() & {"s15", "m04", "m12", "u06", "u12", "x47"})
        with self.assertRaises(ValueError):
            select(self.cases, "test", ["m10"])
        with self.assertRaises(ValueError):
            select(self.cases, "dev", ["m10"])
        config = stage10_c(load_retrieval_config())
        self.assertTrue(config.structural.enabled and config.evidence_recovery)
        self.assertEqual(config.target_planner, "bilingual")

    def test_deletion_markers_and_offsets(self):
        tree = FormexTree()
        xml = ('<root><p>kept</p><?CLG.MDFO ID="a" IDREF="b" ACTION="DELETED" LEVEL="STRUCTURE"?>'
               '<p>obsolete</p><?CLG.MDFC ID="b" IDREF="a"?><p>later</p></root>')
        root = ET.fromstring(xml, parser=ET.XMLParser(target=tree))
        self.assertEqual(tree.deleted, [(root, root[1])])
        with self.assertRaises(ValueError):
            ET.fromstring(xml.replace('ID="b"', 'ID="c"'), parser=ET.XMLParser(target=FormexTree()))
        deleted = {r["chunk_id"] for r in read_jsonl(AUDIT / "deleted.jsonl")}
        self.assertFalse(deleted & self.chunks.keys())
        self.assertTrue(any("10^25" in c["text"] for c in self.chunks.values() if c["article"] == "51"))

    def test_corrective_execution_and_cross_reference(self):
        q = self.by_id["a08"]
        ids = [group[0] for group in q.ref_chunks.values()]
        def retrieve(atoms):
            return dict(node="retrieve", selected_evidence=[dict(atomic_chunk_ids=atoms)],
                        retrieved_chunks=[{}], llm_calls=[])
        trace = [retrieve(ids[:1]), dict(node="correct", pending_queries=[{}]), retrieve(ids)]
        row = dict(agent=dict(status="answered", claims=[], execution_trace=trace))
        result = facts(q, row, self.chunks)
        self.assertFalse(result["first"]["full"])
        self.assertTrue(result["last"]["full"])
        self.assertEqual(result["repairs"], [True])
        self.assertIsNone(result["generation"])
        trace[-1]["retrieved_chunks"][0]["reused_from_round"] = 1
        self.assertEqual(facts(q, row, self.chunks)["corrections"], 0)
        trace[-1]["node"] = "cross"
        self.assertFalse(facts(q, row, self.chunks)["repairs"])

    def test_refusal_schema_offline_binding_and_errors(self):
        data = dict(answerable=False, status="insufficient_evidence", published_claims=[], plan=[], coverage_text={},
                    path=[], generation_excerpts=[])
        decision = dict(reason="Source unavailable", planning="pass", evidence_decision="pass",
                        research_decision="pass", refusal_quote="", external_value_quote="",
                        faithfulness="na", citation_support="na")
        with TemporaryDirectory() as directory:
            path = Path(directory) / "reviews/review.json"
            args = ("hash", data)
            judge_case(path, *args, prepare=True)
            task = json.loads((Path(directory) / "tasks/review.json").read_bytes())
            path.parent.mkdir()
            path.write_text(json.dumps(dict(key=task["key"], reviewer="Codex", decision=decision)))
            verdict, usage = judge_case(path, *args)
            self.assertEqual(verdict["faithfulness"], "na")
            self.assertEqual(verdict["refusal"], "appropriate")
            answer = dict(status="answered", published_claims=["报价为五百欧元"])
            self.assertEqual(refusal_label(answer, dict(refusal_quote="", external_value_quote="五百欧元")), "fabricated")
            self.assertEqual(refusal_label(answer, dict(refusal_quote="", external_value_quote="一美元")), "unknown")
            self.assertEqual(judge_case(path, *args), (verdict, usage))
            with self.assertRaises(ValueError):
                judge_case(path, "changed", data)
        q = self.by_id["u01"]
        results = [dict(facts(q, dict(agent=dict(status=s)), self.chunks), judge=verdict)
                   for s in ("insufficient_evidence", "verification_failed", "error")]
        summary = aggregate(results)
        self.assertEqual(summary["refusal_status"]["value"], 1/3)
        self.assertEqual(summary["refusal_assessed"]["value"], 1/3)
        self.assertEqual(summary["correct_refusal"]["denominator"], 1)
        results[0]["judge"] = {"refusal": "unknown"}
        self.assertIsNone(aggregate(results)["correct_refusal"]["value"])
