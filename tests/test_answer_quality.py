"""Regression tests for scoped repairs, source dates and compact review requests."""
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from test_agent import FakeRetriever, MemoryStore, MockModel, ReguLensAgent, chunk, objective
from regulens.agent import compact_coverage, stage_prompt
from regulens.agent_recovery import retained_claims
from regulens.agent_schema import EvidenceCoverage
from regulens.answer_dates import application_date, deadline_gap, order_deadline
from regulens.answer_scope import (assumed_classification, disclosure_branch, missing_statute, other_enterprise_rule,
                                    project_scope,
                                    separate_classification, separate_production_request)
from regulens.knowledge import active_snapshot, get_chunk
from evaluation.baseline import load_retrieval_config, stage10_c
from test_legal_conditions import positive


PREMISE = ("A provider concludes that its Annex III system is not high-risk. "
           "What must it do before placing it on the market, and must it register?")


class RepairTests(unittest.TestCase):
    def agent(self, model):
        row = chunk()
        return ReguLensAgent(FakeRetriever(lambda _: [row]), model, evidence=MemoryStore([row]))

    @staticmethod
    def extra(data):
        draft = MockModel().generate(data)
        draft["claims"].append(dict(draft["claims"][0], text="单独定义。"))
        return draft

    def test_independent_excess_is_deleted_and_remaining_claim_rechecked(self):
        def verify(data):
            role = "independent" if "定义" in data["claim"] else "direct"
            return dict(scope_role=role, supported=True, reasoning="scope")
        model = MockModel(generate=self.extra, verify=verify)
        result = self.agent(model).invoke("What is the required assessment?")
        self.assertEqual(result["status"], "answered")
        self.assertEqual(len(model.inputs["generate"]), 1)
        self.assertEqual(len(model.inputs["verify"]), 3)
        self.assertEqual([e["node"] for e in result["execution_trace"][-4:]],
                         ["verify", "prune", "verify", "finalize"])
        self.assertNotIn("单独定义", result["answer"])
        self.assertEqual(len(result["citations"]), 1)

    def test_patch_merges_supported_claim_and_veto_still_blocks_publication(self):
        for veto in (False, True):
            def generate(data):
                if "repair" not in data:
                    return self.extra(data)
                self.assertEqual(data["retained_claims"][0]["text"], "提供者应进行评估。")
                patch = MockModel().generate(data)
                patch["claims"][0]["text"] = "补充必要限定。"
                return patch

            def verify(data):
                if "单独定义" in data["claim"]:
                    return dict(supported=False, reasoning="partial", scope_role="mixed", failure_kind="other")
                return dict(supported=not (veto and len(model.inputs["verify"]) == 3),
                            reasoning="rechecked", scope_role="direct")

            model = MockModel(generate=generate, verify=verify)
            result = self.agent(model).invoke("What is required?")
            self.assertEqual(len(model.inputs["verify"]), 4)
            self.assertEqual(result["status"], "verification_failed" if veto else "answered")
            self.assertEqual([c["text"] for c in result["claims"]], [] if veto else [
                "提供者应进行评估。", "补充必要限定。"])

    def test_non_safety_limitation_is_not_replaced_by_the_override(self):
        source = dict(chunk(), text="Systems solely used for non-safety related aspects shall not qualify as safety components.")

        def generate(data):
            draft = MockModel().generate(data)
            draft["claims"][0]["text"] = ("仅限非安全用途时不属于安全组件。" if "repair" in data else "不属于安全组件。")
            return draft

        model = MockModel(generate=generate)
        agent = ReguLensAgent(FakeRetriever(lambda _: [source]), model, evidence=MemoryStore([source]))
        result = agent.invoke("Does this count as a safety component?")
        self.assertEqual(result["status"], "answered")
        self.assertEqual(result["generation_attempts"], 2)
        self.assertEqual(model.inputs["generate"][1]["repair"][0]["kind"], "missing_condition")
        self.assertEqual(len(model.inputs["verify"]), 1)

    def test_override_prompt_does_not_assume_the_base_condition(self):
        source = dict(chunk(), text="Notwithstanding paragraph 1a, systems shall qualify as safety components.")
        model = MockModel()
        agent = ReguLensAgent(FakeRetriever(lambda _: [source]), model, evidence=MemoryStore([source]))
        agent.invoke("Does this count as a safety component?")
        request = model.inputs["generate"][0]
        self.assertEqual(request["source_conditions"][0]["relation"], "override")
        self.assertIn("完整前提", request["answer_scope"])
        self.assertNotIn("在题述情形下", request["answer_scope"])

    def test_changed_excerpt_invalidates_previous_support(self):
        state = dict(claims=[dict(citations=[dict(chunk_id="a", quote="original")])], recovery={"keep": [1]})
        self.assertFalse(retained_claims(state, {"c1": chunk()}, {"c1": {"e1": "different"}}))

    def test_given_finding_is_not_a_question_about_classification(self):
        self.assertTrue(separate_classification(PREMISE, "画像时仍属高风险。"))
        self.assertFalse(separate_classification(PREMISE, "画像时仍须注册。"))
        self.assertFalse(assumed_classification(PREMISE + " Is that finding correct?"))


class ReviewTests(unittest.TestCase):
    def test_deadline_and_eligibility_cutoff_are_distinct(self):
        quotes = ["Placed before 2 August 2026, providers shall comply by 2 December 2026."]
        self.assertFalse(deadline_gap("在2026年8月2日前上市的，不迟于2026年12月2日合规。", quotes))
        self.assertIn("不迟于", deadline_gap("须在2026 年 12 月 2 日之前合规。", quotes))
        self.assertFalse(deadline_gap("应在2026年12月2日之前合规。", ["Before 2 December 2026."]))

    def test_adverb_order_changes_only_the_bound_deadline(self):
        text = "须于 2027 年 8 月 2 日不迟于投入运行。"
        self.assertEqual(order_deadline(text, ["operational by 2 August 2027."]),
                         "须不迟于2027年8月2日投入运行。")
        self.assertEqual(order_deadline(text, ["operational before 2 August 2027."]), text)
        self.assertTrue(deadline_gap("在2027年08月02日前", ["operational by 2 August 2027."]))

    def test_application_date_not_entry_into_force(self):
        row = dict(chunk(paragraph=None), text="It shall apply from 3 March 2028.")
        question = "From what date does the EU AI Act generally apply?"
        self.assertTrue(application_date(question, row))
        self.assertFalse(application_date(question, dict(row, article=None, recital="1")))
        self.assertFalse(application_date(question, dict(row, text="This Regulation shall enter into force tomorrow.")))
        self.assertFalse(application_date("When does the prohibition apply?", row))

    def test_definition_focus_preserves_multi_part_and_cross_referenced_terms(self):
        entries = {"a": dict(chunk(), definition="1", text="(1) ‘system’ means a machine;"),
                   "b": dict(chunk(), definition="2", text="(2) ‘provider’ means a person;"),
                   "c": dict(chunk(), article=None, recital="2", text="Background.")}
        excerpts = {k: {"e1": v["text"]} for k, v in entries.items()}
        question = "How does the Regulation define a 'system'?"
        self.assertEqual(project_scope(question, entries, excerpts), {"a": excerpts["a"]})
        self.assertEqual(project_scope(question + " Explain its scope.", entries, excerpts), excerpts)
        entries["a"]["text"] = "(1) ‘system’ means a machine defined by Article 40;"
        self.assertEqual(project_scope(question, entries, excerpts), excerpts)

    def test_enterprise_permission_never_substitutes_for_a_different_actor(self):
        row = dict(chunk(), text="1. SMEs, including start-ups, may use simplified procedures.")
        self.assertTrue(other_enterprise_rule("How is this scaled for an SMC?", row))
        for question in ("How is this scaled for an SME?", "Compare SMEs and SMCs.", "What does Article 6 say for SMCs?"):
            self.assertFalse(other_enterprise_rule(question, row))
        both = dict(row, text="SMEs may apply jointly with SMCs.")
        self.assertFalse(other_enterprise_rule("Which rule for SMCs?", both))

    def test_wrong_statute_does_not_become_supported_by_analogous_evidence(self):
        question = "What is the fine under the Example Act?"
        self.assertIsNotNone(missing_statute(question, [chunk()]))
        self.assertIsNone(missing_statute("What is the fine under the EU AI Act?", [chunk()]))
        self.assertIsNone(missing_statute(question, [{"text": "As defined by the Example Act."}]))
        self.assertIsNone(missing_statute("Compare the EU AI Act with the Example Act.", [chunk()]))

    def test_request_trigger_is_separate_from_premarket_duties(self):
        text = "若主管机关提出要求，提供者应提交文件。"
        quotes = ["Upon request of the competent authorities, the provider shall supply documentation."]
        self.assertTrue(separate_production_request(PREMISE, text, quotes))
        self.assertFalse(separate_production_request(PREMISE, "须注册。" + text, quotes))
        self.assertFalse(separate_production_request(PREMISE + " What if requested by an authority?", text, quotes))

    def test_deep_fake_branch_keeps_complete_qualification(self):
        text = ("Deployers of content constituting a deep fake shall disclose it. The exception is limited "
                "to disclosure that does not hamper display.")
        parts = {"c1": {"e1": text, "e2": "AI that generates or manipulates text..."},
                 "c2": {"e1": "Background on quality."}}
        aliases = {"c1": chunk(), "c2": dict(chunk(), article=None, recital="3")}
        question = "What must a deployer disclose when it publishes a deep fake that is part of a satirical work?"
        self.assertEqual(disclosure_branch(question, aliases, parts), {"c1": {"e1": text}})
        self.assertEqual(disclosure_branch(question + " What about text?", aliases, parts), parts)

    def test_compact_requests_keep_exact_source_and_branch_instructions(self):
        prompts = ReguLensAgent(None, None, evidence=MemoryStore()).prompts
        req = compact_coverage(dict(original_question="What rule?",
                                    objective=dict(subquery_id="q1", question="What rule?", purpose="What rule?"),
                                    evidence=[dict(chunk_id="c1", article="2", text="A  B", recital=None)]))
        self.assertEqual(req["objective"], {"subquery_id": "q1"})
        self.assertEqual(req["evidence"][0], {"chunk_id": "c1", "article": "2", "text": "A  B"})
        self.assertNotIn(prompts["coverage_links"], stage_prompt(prompts, "coverage", req))
        req["rule_links"] = [{}]
        self.assertIn(prompts["coverage_links"], stage_prompt(prompts, "coverage", req))
        verify = stage_prompt(prompts, "verify", {"condition_sources": [{}], "cross_references": [{}]})
        for part in ("verify_cross", "verify_conditions"):
            self.assertIn(prompts[part], verify)
            self.assertNotIn(prompts[part], stage_prompt(prompts, "verify", {}))
        self.assertNotIn("{cross}", verify)
        self.assertNotIn("{conditions}", verify)

    def test_only_unchanged_covered_input_can_be_reused(self):
        config = SimpleNamespace(target_planner="bilingual", evidence_recovery=True)
        agent = ReguLensAgent(SimpleNamespace(config=config), None, evidence=MemoryStore())
        state = dict(strategy="E", target_planning={"status": "planned"}, original_question="What rule?",
                     work=["q1"], explicit_locations=[], sub_queries=[objective("q1", "What rule?")],
                     merged_chunks=[chunk()], graded_chunks=[dict(chunk_id="a", subquery_id="q1", relevance="Relevant")])
        ask = Mock(return_value=EvidenceCoverage(subquery_id="q1", supporting_chunk_ids=["c1"],
                                                coverage_status="Covered", missing_information="", reasoning="ok"))
        state.update(agent._coverage(state, ask))
        state.update(agent._coverage(state, ask))
        self.assertEqual(state["coverage_reused"], ["q1"])
        self.assertEqual(ask.call_count, 1)
        state["merged_chunks"][0]["text"] += " New condition."
        ask.return_value = ask.return_value.model_copy(update={"supporting_chunk_ids": ["c1"]})
        state.update(agent._coverage(state, ask))
        self.assertEqual(ask.call_count, 2)



DEV = (Path(__file__).resolve().parents[1] / "experiments/runs/dev" /
       "baseline_20261212_223631_496339/observations")


@unittest.skipUnless(DEV.is_dir(), "Dev traces unavailable")
class HistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        snapshot = active_snapshot()
        store = SimpleNamespace(get_chunk=lambda cid: get_chunk(snapshot, cid))
        cls.agent = ReguLensAgent(SimpleNamespace(config=stage10_c(load_retrieval_config())), None, evidence=store)

    def archived(self, case):
        return json.loads((DEV / f"{case}.json").read_text(encoding="utf8"))["agent"]

    def test_prune_first_drafts_without_rewriting_the_approved_claims(self):
        for case, expected in (("s17", [1]), ("s21", [1, 3])):
            with self.subTest(case=case):
                state = self.archived(case)
                trace = state["execution_trace"]
                first = next(i for i, e in enumerate(trace) if e["node"] == "generate")
                draft = trace[first]["claims"]
                feedback = trace[first + 1]["verification_result"]["claims"]
                state.update(claims=draft, generation_attempts=1, verification_result={}, recovery={})
                roles = iter(d["scope_role"] for d in feedback)

                def assess(stage, data, schema):
                    result = positive(stage, data, schema)
                    result.scope_role = next(roles)
                    return result

                state.update(self.agent._verify(state, assess))
                self.assertEqual(state["recovery"]["action"], "prune")
                state.update(self.agent._prune(state, None))
                self.assertEqual(state["claims"], [draft[i - 1] for i in expected])
                self.assertFalse(state["verification_result"])
                self.assertTrue(self.agent._verify(state, positive)["verification_result"]["passed"])

    def test_verify_reconstructs_scope_from_quotes(self):
        path = DEV.parents[1] / "baseline_20261212_224705_134027/observations/x78.json"
        if not path.exists():
            self.skipTest("Dev trace unavailable")
        state = json.loads(path.read_text(encoding="utf8"))["agent"]
        state["coverage_assessments"][0]["reasoning"] = "untrusted assessment"
        state["evidence_selection"]["rule_links"] = []
        spy = Mock(side_effect=positive)
        self.agent._check_draft(state, spy)
        payload = spy.call_args.args[1]
        link, = payload["scope_comparison"]["citation_indices"]
        self.assertEqual((link["base"], link["special"]), (1, 2))
        self.assertEqual(link["referenced_paragraphs"], ["4", "5"])
        self.assertEqual(link["relation"], "outside_scope")
        self.assertNotIn("untrusted assessment", str(payload))

    def test_recital_does_not_displace_operative_application_date(self):
        state = self.archived("s02")
        first = next(e for e in state["execution_trace"] if e["node"] == "retrieve")
        state.update(merged_chunks=[], graded_chunks=[], coverage_assessments=[])
        selection = {}
        rows = self.agent._merge(state, first["retrieved_chunks"], [], selection=selection)
        date, = [r for r in rows if application_date(state["original_question"], r)]
        self.assertEqual(date["article"], "113")
        self.assertIn(date["chunk_id"], selection["recovered_candidates"])

    def test_media_limitation_kept_without_recital_gloss(self):
        state = self.archived("x52")
        aliases, parts, _, _ = self.agent._generation_sources(state)
        alias, = aliases
        self.assertEqual(aliases[alias]["article"], "50")
        text, = parts[alias].values()
        self.assertIn("does not hamper", text)
        self.assertIn("satirical", text)
        self.assertIn("shall not apply", text)
