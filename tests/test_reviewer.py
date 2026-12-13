import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import httpx

from evaluation.baseline_score import judge_case
from evaluation.command import dispatch
from evaluation.reviewer import configure


class ReviewerTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name) / "llm"
        self.path = self.base / "reviews/q.json"
        self.data = dict(answerable=True, status="answered", generation_excerpts=[["test"]],
                         plan=[], path=[], coverage_text={})
        self.settings = dict(REGULENS_JUDGE_BASE_URL="https://example.invalid/v1",
                             REGULENS_JUDGE_MODEL="test-model", REGULENS_JUDGE_API_KEY="private-token")

    def configure(self):
        with patch("evaluation.reviewer.os.getenv", self.settings.get), patch("evaluation.reviewer.env_values", return_value={}):
            return configure(self.base, True)

    @patch("evaluation.reviewer.httpx.post")
    def test_shared_rubric_resume_and_offline_replay(self, post):
        reviewer, invoke = self.configure()
        decision = dict(reason="ok", planning="na", research_decision="na", evidence_decision="na",
                        legal="pass", completeness="partial", faithfulness="pass", citation_support="pass")
        post.return_value = httpx.Response(200, request=httpx.Request("POST", "https://example.invalid"),
            json=dict(choices=[dict(message=dict(content=json.dumps(decision)))], usage=dict(prompt_tokens=5)))
        args = self.path, "hash", self.data
        result = judge_case(*args, reviewer=reviewer, invoke=invoke)
        self.assertEqual(result[1]["input_tokens"], 5)
        self.assertEqual(result, judge_case(*args, reviewer=reviewer, invoke=invoke))
        self.assertEqual(configure(self.base, False), (reviewer, None))
        self.assertEqual(result, judge_case(*args, reviewer=reviewer))
        post.assert_called_once()
        codex = self.base.parent / "codex"
        judge_case(codex / "reviews/q.json", "hash", self.data, prepare=True)
        def request(folder):
            return json.loads((folder / "tasks/q.json").read_bytes())["request"]
        self.assertEqual(request(codex), dict(request(self.base), reviewer="Codex"))
        for file in self.base.rglob("*.json"):
            self.assertNotIn("private-token", file.read_text("utf8"))
        with self.assertRaises(ValueError):
            judge_case(*args)
        self.settings["REGULENS_JUDGE_MODEL"] = "different"
        with self.assertRaises(ValueError):
            self.configure()

    @patch("evaluation.baseline.report", return_value=0)
    @patch("evaluation.baseline.load_cases", return_value=[])
    @patch("evaluation.baseline.Corpus.pinned")
    def test_only_explicit_llm_evaluation_invokes(self, pinned, load_cases, report):
        folder = self.base.parent
        (folder / "manifest.json").write_text(json.dumps(dict(knowledge_snapshot=dict(data_version="test"))))
        for command, options, mode, prepare, invoke in (
            ("evaluate", [], "codex", True, False),
            ("replay", [], "codex", False, False),
            ("evaluate", ["--reviewer", "llm"], "llm", False, True),
            ("replay", ["--reviewer", "llm"], "llm", False, False),
        ):
            self.assertEqual(dispatch([command, str(folder), *options]), 0)
            self.assertEqual(report.call_args.kwargs, dict(prepare=prepare, archive=False, reviewer=mode, invoke=invoke))

    def test_missing_config_and_invalid_output(self):
        self.settings["REGULENS_JUDGE_MODEL"] = ""
        with self.assertRaises(ValueError):
            self.configure()
        with self.assertRaises(ValueError):
            judge_case(self.path, "hash", self.data, reviewer="LLM/test", invoke=lambda _: ({}, {}))
        self.assertFalse(self.path.exists())
