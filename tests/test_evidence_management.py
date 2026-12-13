"""Replay Dev node outputs without generation, external services or evaluation labels."""
import json
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

from test_agent import MemoryStore, ReguLensAgent, chunk
from evaluation.run import stage10_c
from test_evidence_recovery import row
from regulens.agent import prior_support
from regulens.dual_retrieval import BODY_TOKENS, atomic_ids, select_covered_evidence
from regulens.knowledge import active_snapshot, get_chunk
from regulens.retrieval_config import load_retrieval_config


DEV = (Path(__file__).resolve().parents[1] / "experiments/runs/dev" /
       "baseline_20261212_175801_593305/observations")


class EvidenceManagementTests(unittest.TestCase):
    def test_invalid_vote_cannot_publish_or_erase_previous_support(self):
        agent = ReguLensAgent(None, None, evidence=MemoryStore())
        state = dict(original_question="What rule?", explicit_locations=[], work=["q"],
                     sub_queries=[dict(subquery_id="q", question="What rule?", purpose="rule",
                                       expected_evidence="rule")],
                     merged_chunks=[chunk()], evidence_selection={"prior_support": {"q": ["a"]}},
                     graded_chunks=[dict(subquery_id="q", chunk_id="a", relevance="Relevant")])

        def invalid_vote(node, data, schema):
            self.assertTrue(data["evidence"][0]["previously_supported"])
            return schema(subquery_id="q", supporting_chunk_ids=["c999"], coverage_status="Covered",
                          missing_information="", reasoning="Invalid pointer")

        state.update(agent._coverage(state, invalid_vote))
        self.assertEqual(state["coverage_assessments"][0]["coverage_status"], "Missing")
        self.assertEqual(state["sub_queries"][0]["status"], "incomplete")
        self.assertEqual(prior_support(state), {"q": ["a"]})

    def test_restore_overrides_supplemental_definition_filter(self):
        rule = dict(chunk(), text="The obligation applies to operators.")
        definitions = [dict(chunk(term), definition=str(i), text=f"‘{term}’ means an entity.")
                       for i, term in enumerate(["operator", "supplier"], 1)]
        config = SimpleNamespace(structural=SimpleNamespace(enabled=True))
        agent = ReguLensAgent(SimpleNamespace(config=config), None, evidence=MemoryStore([rule, *definitions]))
        state = dict(original_question="Who is covered?", sub_queries=[{"subquery_id": "q"}],
                     merged_chunks=[rule, dict(chunk("group"), atomic_chunk_ids=["operator", "supplier"])],
                     evidence_selection={"prior_support": {"q": ["a"]}},
                     graded_chunks=[dict(subquery_id="q", chunk_id="group", relevance="Partially Relevant")],
                     coverage_assessments=[dict(supporting_chunk_ids=["a", "group"])])
        self.assertEqual([a["chunk_id"] for a in agent._answer_evidence(state)], ["a", "operator"])
        state["recovery"] = {"restore_ids": ["group"]}
        self.assertEqual([a["chunk_id"] for a in agent._answer_evidence(state)], ["a", "operator", "supplier"])

    def test_new_round_cannot_displace_support_beyond_candidate_window(self):
        tokenizer = SimpleNamespace(encode=lambda text, **_: SimpleNamespace(ids=text.split()))
        rows = [row("overlap", "a", 30, "q2", 1, ["base", "other"]),
                row("large", "b", BODY_TOKENS, "q2", 2)]
        rows.extend(row(str(i), "c", 15, "q2", i) for i in range(3, 24))
        rows.append(row("base", "a", 10, "q1", 1))
        selected, tokens = select_covered_evidence(rows, tokenizer, 2, reserved=["base"])
        self.assertEqual([r["chunk_id"] for r in selected], ["base", "3"])
        self.assertEqual(tokens, 25)

    def test_only_current_goal_specific_support_is_reserved(self):
        state = dict(merged_chunks=[dict(chunk_id="a", article="2"), dict(chunk_id="b", recital="1")],
                     graded_chunks=[dict(subquery_id=q, chunk_id=c, relevance=g) for q, c, g in [
                         ("q1", "a", "Relevant"), ("q2", "a", "Irrelevant"),
                         ("q1", "b", "Partially Relevant"), ("q1", "stale", "Relevant")]],
                     coverage_assessments=[dict(subquery_id=q, coverage_status="Covered",
                                                supporting_chunk_ids=["a", "b", "stale"]) for q in ("q1", "q2")])
        self.assertEqual(prior_support(state), {"q1": ["a"]})

    @unittest.skipUnless(DEV.is_dir(), "Dev traces not installed")
    def test_cross_to_generator(self):
        config = stage10_c(load_retrieval_config())
        if not (config.embedding.path / "tokenizer.json").exists():
            self.skipTest("Local embedding tokenizer not installed")
        snapshot = active_snapshot()
        for case, required in [
            ("x68", {("17", "2"): "proportionate"}),
            ("x78", {("99", "3"): "whichever is higher", ("99", "6a"): "paragraphs 4 and 5"}),
        ]:
            with self.subTest(case=case):
                archived = json.loads((DEV / f"{case}.json").read_text(encoding="utf8"))["agent"]
                retrieve, grade, coverage, cross, regrade, reassess = archived["execution_trace"][3:9]
                store = SimpleNamespace(get_chunk=lambda cid: get_chunk(snapshot, cid),
                                        expand=Mock(return_value=cross["cross_reference_chunks"]))
                agent = ReguLensAgent(SimpleNamespace(config=config), None, evidence=store)
                state = {k: archived[k] for k in ("original_question", "strategy", "target_planning",
                                                 "explicit_locations", "cross_reference")}
                state.update(merged_chunks=[], graded_chunks=[], coverage_assessments=[],
                             retrieved_chunks=retrieve["retrieved_chunks"], cross_reference_chunks=[],
                             sub_queries=coverage["sub_queries"], verification_result={})
                state["merged_chunks"] = agent._merge(state, state["retrieved_chunks"], [])
                self.assertEqual([r["chunk_id"] for r in state["merged_chunks"]], retrieve["merged_chunk_ids"])
                state.update(graded_chunks=grade["graded_chunks"], coverage_assessments=coverage["coverage_assessments"])
                initial = set(state["coverage_assessments"][0]["supporting_chunk_ids"])
                self.assertTrue(initial - set(cross["merged_chunk_ids"]))
                state.update(agent._cross(state, None))
                selected = state["merged_chunks"]
                self.assertTrue(initial <= {r["chunk_id"] for r in selected})
                self.assertTrue({r["chunk_id"] for r in selected} - set(retrieve["merged_chunk_ids"]))
                self.assertEqual(state["evidence_selection"]["unavailable_support"], [])
                self.assertLessEqual(len(selected), agent.config.top_k)
                self.assertLessEqual(state["evidence_selection"]["body_tokens"], BODY_TOKENS)
                atoms = [cid for r in selected for cid in atomic_ids(r)]
                self.assertEqual(len(atoms), len(set(atoms)))

                # Rebind archived grades and the narrower second vote to NEW aliases.
                labels = {g["chunk_id"]: g["relevance"] for g in regrade["graded_chunks"]}
                previous = {g["chunk_id"] for g in grade["graded_chunks"]}
                new = [r["chunk_id"] for r in selected if r["chunk_id"] not in previous]

                def grade_again(node, data, schema):
                    return schema(grades=[dict(chunk_id=item["chunk_id"], relevance=labels.get(cid, "Irrelevant"))
                                          for item, cid in zip(data["chunks"], new, strict=True)])

                state.update(agent._grade(state, grade_again))
                vote = reassess["coverage_assessments"][0]

                def assess_again(node, data, schema):
                    ids = [g["chunk_id"] for g in state["graded_chunks"]
                           if g["relevance"] in {"Relevant", "Partially Relevant"}]
                    # Coverage may focus the graded pool. Bind by the actual
                    # passage, never by the position of an omitted sibling.
                    by_text = {r["text"]: r["chunk_id"] for r in selected if r["chunk_id"] in ids}
                    self.assertEqual(len(by_text), len(ids))
                    visible = [by_text[item["text"]] for item in data["evidence"]]
                    if case == "x78":
                        self.assertEqual(data["rule_links"][0]["relation"], "outside_scope")
                        self.assertEqual(len(visible), 2)
                    else:
                        # The permission for SMEs is not a rule for SMCs.
                        other, = [r for r in selected if r["article"] == "63" and r["paragraph"] == "1"]
                        self.assertIn("SMEs, including start-ups, may", other["text"])
                        self.assertIn(other["chunk_id"], ids)
                        self.assertEqual(visible, [cid for cid in ids if cid != other["chunk_id"]])
                    aliases = [item["chunk_id"] for item, cid in zip(data["evidence"], visible, strict=True)
                               if cid in vote["supporting_chunk_ids"]]
                    self.assertTrue(aliases)
                    return schema(**{**vote, "supporting_chunk_ids": aliases})

                state.update(agent._coverage(state, assess_again))
                captured = {}
                with self.assertRaises(StopIteration):
                    agent._generate(state, Mock(side_effect=StopIteration), observation=captured)
                sent = captured["request"]["evidence"]
                self.assertLess(len(sent), len(atoms))
                if case == "x68":
                    definitions = [a["definition"] for a in captured["source_evidence"].values() if a["definition"]]
                    self.assertEqual(definitions, ["14a", "14b"])
                    self.assertLessEqual(len(sent), 4)
                else:
                    self.assertEqual(len(sent), 2)
                for location, phrase in required.items():
                    excerpts = [text for r in sent if (r["article"], r["paragraph"]) == location
                                for text in r["excerpts"].values()]
                    self.assertIn(phrase, " ".join(" ".join(excerpts).split()))
