"""Offline console safeguards."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from types import SimpleNamespace
from unittest.mock import patch, PropertyMock

from evaluation import cli


class ConsoleTests(unittest.TestCase):
    def setUp(self):
        self.config = cli.base.stage10_c(cli.base.load_retrieval_config())

    def test_locked_id_never_captured(self):
        with patch.object(cli.base, "capture") as capture:
            with self.assertRaises(ValueError):
                cli.dev(["a01"], cli.base.MODEL, self.config)
            capture.assert_not_called()

    def test_partial_custom_test_rejected_before_service_access(self):
        with patch.object(cli.base, "installed") as installed:
            with patch.object(cli.base, "load_cases", return_value=[SimpleNamespace(split="test", question_id="a01")]), self.assertRaisesRegex(ValueError, "complete frozen split"):
                cli.base.capture(None, [SimpleNamespace(split="test")], None, {}, config=self.config)
            installed.assert_not_called()

    def test_menu_forwards_selected_model_and_profile_to_dev(self):
        with patch.object(cli, "available_models", return_value=[cli.base.MODEL, "local"]), \
             patch.object(cli, "profiles", return_value=[("other", self.config)]), \
             patch.object(cli, "dev") as dev, patch("builtins.print"), \
             patch("builtins.input", side_effect=["1", "2", "2", "1", "3", "a05", "0"]):
            cli.main()
            dev.assert_called_once_with(["a05"], "local", self.config)
            self.assertIs(dev.call_args.args[2], self.config)

    def test_bad_structural_index_stops_before_agent(self):
        with patch.object(cli.base.Retriever, "_dense", new_callable=PropertyMock), \
             patch.object(cli.base.Retriever, "_bm25", new_callable=PropertyMock), \
             patch.object(cli.base.Retriever, "_structural_dense", new_callable=PropertyMock,
                          side_effect=RuntimeError("stale")), \
             patch.object(cli.base, "installed"), patch.object(cli.base, "ObservedModel"), \
             patch.object(cli.base, "ReguLensAgent") as agent:
            with self.assertRaisesRegex(RuntimeError, "stale"):
                cli.ask("question", cli.base.MODEL, self.config)
            agent.assert_not_called()

    def test_custom_has_no_benchmark_dependency(self):
        with TemporaryDirectory() as tmp, patch.object(cli, "RUNS", Path(tmp)), \
             patch.object(cli.base, "load_cases", side_effect=AssertionError), \
             patch.object(cli.base, "installed", return_value={"models": {"local": "abc"}}), \
             patch.object(cli.base, "Retriever"), patch.object(cli.base, "ObservedModel"), \
             patch.object(cli.base, "SnapshotEvidence"), patch.object(cli.base, "ReguLensAgent") as agent, \
             patch.object(cli.base, "provenance", return_value={"agent_model": {}}):
            agent.return_value.invoke.return_value = dict(status="unclear", answer="补充问题", llm_calls=1,
                                                         token_usage={"input": 23, "output": 4})
            cli.ask("自己的问题", "local", self.config)
            agent.return_value.invoke.assert_called_once_with("自己的问题", strategy="E")
            folder, = Path(tmp, "custom").iterdir()
            result = json.loads((folder / "result.json").read_bytes())
            self.assertEqual(result["efficiency"]["tokens"]["input"]["sum"], 23)
            self.assertNotIn("expected", result)
            self.assertEqual(json.loads((folder / "manifest.json").read_bytes())["kind"], "custom")
