"""Regression coverage for the bilingual Agent plan and its rollback path."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from regulens.agent import AgentConfig, ReguLensAgent
from regulens.retrieval_targets import TargetPlan, complete_grounded_targets, target_request, validate_plan

QUESTION = "第 7 条的义务何时适用？"
TARGET = {
    "target_id": "q1",
    "target_description": "第 7 条义务的适用日期",
    "original_language": "zh",
    "original_query": "第 7 条义务开始适用的日期",
    "corpus_language_query": "Article 7 obligations entry into force and application date",
    "target_type": "applicability_date",
}


class BilingualTargetTests(TestCase):
    def test_channels_and_ungrounded_provision(self):
        target, = validate_plan(QUESTION, "zh", TargetPlan(targets=[TARGET]))
        request = target_request(target)
        self.assertEqual(request["target"], TARGET)
        for field in ("dense_query", "sparse_query", "rerank_query"):
            self.assertEqual(request[field], TARGET["corpus_language_query"])
        with self.assertRaisesRegex(ValueError, "provision reference"):
            validate_plan(QUESTION, "zh", TargetPlan(
                targets=[dict(TARGET, corpus_language_query="Article 8 application date")]))

        with self.assertRaisesRegex(ValueError, "numbers absent"):
            validate_plan(QUESTION, "zh", TargetPlan(
                targets=[dict(TARGET, corpus_language_query="Article 7 obligations apply within 30 days")]))

    def test_agent_uses_plan_or_global_ce_with_structural_disabled(self):
        agent = ReguLensAgent.__new__(ReguLensAgent)
        agent.config = AgentConfig()
        agent.retriever = SimpleNamespace(
            config=SimpleNamespace(target_planner="bilingual", structural=SimpleNamespace(enabled=False)),
        )

        for valid in (True, False):
            with self.subTest(valid=valid):
                state = dict(original_question=QUESTION, input_language="zh", strategy="C",
                             task_type="Single-hop", merged_chunks=[], retrieved_chunks=[],
                             cross_reference_chunks=[], retriever_calls=0, retrieval_round=0)

                def ask(stage, data, schema):
                    self.assertEqual(stage, "bilingual_targets")
                    self.assertEqual(data, dict(original_question=QUESTION, original_language="zh"))
                    query = TARGET if valid else dict(TARGET, corpus_language_query="Article 8 application")
                    return schema(targets=[query])

                def retrieve(question, targets, *, top_k, metrics):
                    self.assertEqual(question, QUESTION)
                    self.assertEqual(top_k, 10)
                    self.assertEqual(list(targets), ["q1"] if valid else [])
                    if valid:
                        self.assertEqual(targets["q1"]["rerank_query"], TARGET["corpus_language_query"])
                    metrics.update(ranking=[], target_rankings={"q1" if valid else "global": {"ranking": []}})

                agent.retriever.retrieve_objectives = retrieve
                state.update(agent._decompose(state, ask))
                self.assertEqual(state["target_planning"]["status"], "planned" if valid else "global_fallback")
                state.update(agent._expand(state, None))
                with patch.object(agent, "_merge", return_value=[]):
                    result = agent._retrieve(state, None)
                self.assertEqual(result["retriever_calls"], 1)

    def test_grounded_facts_from_question_are_independent(self):
        target, = validate_plan(QUESTION, "zh", TargetPlan(targets=[TARGET]))
        question = "第 7 条的禁令自何时起适用，违规罚款是什么？"
        targets = complete_grounded_targets(question, "zh", [target])
        self.assertEqual([t.target_type for t in targets], ["prohibition", "applicability_date"])
        self.assertIn("Article 7", targets[0].corpus_language_query)
        self.assertNotIn("Article", targets[1].corpus_language_query)
        self.assertIn("entry into force", targets[1].corpus_language_query)

        question = "模型训练使用 6 × 10^22 次浮点运算，提供者是否豁免？"
        exception = target.model_copy(update={"target_type": "exception"})
        targets = complete_grounded_targets(question, "zh", [exception])
        self.assertEqual([t.target_type for t in targets], ["threshold", "exception"])
        self.assertIn("6 × 10^22", targets[0].corpus_language_query)
        self.assertIn("presumption", targets[0].corpus_language_query)
