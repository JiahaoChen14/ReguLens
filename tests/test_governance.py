"""Offline contracts for current runs and distributed documentation."""
from contextlib import closing
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import httpx

from evaluation import baseline, cli, command
from regulens.agent_model import ChatModel, connection
from regulens.agent_schema import EvidenceSupport
from scripts.check_links import broken


class GovernanceTests(unittest.TestCase):
    def test_markdown(self):
        self.assertEqual(list(broken()), [])

    def test_example_empty(self):
        for line in (baseline.ROOT / ".env.example").read_text(encoding="utf-8-sig").splitlines():
            if line.partition("=")[0].endswith("_API_KEY"):
                self.assertFalse(line.partition("=")[2].strip())

    def test_local_capabilities_not_name(self):
        def reply(request):
            if request.url.path == "/api/tags":
                return httpx.Response(200, json={"models": [{"name": "deepseek-local"}, {"name": "embed"}]})
            name = json.loads(request.content)["model"]
            return httpx.Response(200, json={"capabilities": ["completion" if name == "deepseek-local" else "embedding"]})
        client = httpx.Client(base_url=baseline.OLLAMA, transport=httpx.MockTransport(reply))
        with patch.object(cli.httpx, "Client", return_value=client):
            self.assertEqual(cli.available_models(), ["deepseek-local"])

    def test_compatible_model(self):
        def reply(request):
            self.assertEqual(request.url.path, "/v1/chat/completions")
            self.assertEqual(json.loads(request.content)["model"], "my-model")
            return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}],
                                            "usage": {"prompt_tokens": 5, "completion_tokens": 2}})
        with closing(ChatModel(*connection("openai_compatible", "my-model", "https://example.org/v1"))) as model:
            model.client.close()
            model.client = httpx.Client(transport=httpx.MockTransport(reply))
            self.assertEqual(model.complete("verify", "check", {}, EvidenceSupport).input_tokens, 5)
        with self.assertRaises(ValueError):
            ChatModel("openai_compatible", "https://example.org/?key=bad", "name")

    def test_selection_and_exploratory_manifest(self):
        cases = [SimpleNamespace(split="test", question_id=q) for q in ("a", "b")]
        with self.assertRaises(ValueError):
            baseline.select(cases, "test", ["a"])
        subset = baseline.select(cases, "test", ["a"], exploratory=True)
        with self.assertRaises(ValueError):
            baseline.select(cases, "test", ["a", "a"], exploratory=True)
        corpus = SimpleNamespace(path=Path("."))
        with (TemporaryDirectory() as tmp, patch.object(baseline, "load_cases", return_value=cases),
              patch.object(baseline, "Retriever") as retriever, patch.object(baseline, "SnapshotEvidence"),
              patch.object(baseline, "ReguLensAgent"),
              patch.object(baseline, "provenance", return_value={"agent_model": {}, "agent": {}}),
              patch.object(baseline, "observe", return_value={"errors": {}}) as observe):
            retriever.return_value.__enter__.return_value.corpus = corpus
            for kind, data in [("formal", cases), ("exploratory", subset)]:
                folder = Path(tmp) / kind
                kwargs = dict(provider="openai_compatible", endpoint="https://example.org", model_name="custom",
                              strategy="corrective", exploratory=kind == "exploratory", profile="configured", mode="bm25")
                baseline.capture(folder, data, corpus, {}, **kwargs)
                manifest = json.loads((folder / "manifest.json").read_bytes())
                self.assertEqual(manifest["run_mode"], kind)
                self.assertEqual(manifest["question_ids"], [q.question_id for q in data])
                self.assertEqual(observe.call_args.args[4], "D")
                with self.assertRaises(FileExistsError):
                    baseline.capture(folder, data, corpus, {}, **kwargs)

    def test_profiles_and_validation(self):
        self.assertEqual(baseline.workflow_name("E"), "cross-reference")
        with self.assertRaises(ValueError):
            baseline.validate_mode(baseline.stage10_c(baseline.load_retrieval_config()), "dense")
        with patch.object(baseline, "installed", side_effect=AssertionError):
            self.assertEqual(command.main(["validate"]), 0)
