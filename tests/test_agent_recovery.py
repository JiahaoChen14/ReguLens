"""Exercise failure routing through the compiled graph with controlled model responses."""
import unittest

from test_agent import AgentConfig, FakeRetriever, MemoryStore, MockModel, ReguLensAgent, chunk


def rejected(kind):
    return {"supported": False, "failure_kind": kind, "reasoning": "Missing the health and safety condition."}


class RecoveryTests(unittest.TestCase):
    def run_agent(self, model, *batches, config=None, strategy="E"):
        batches = batches or ([chunk()],)
        calls = iter(batches)
        store = MemoryStore([row for batch in batches for row in batch])
        agent = ReguLensAgent(FakeRetriever(lambda _: next(calls)), model, config=config, evidence=store)
        self.result = agent.invoke("Which assessment is required?", strategy=strategy)
        self.nodes = [event["node"] for event in self.result["execution_trace"]]
        self.plans = [event["recovery"] for event in self.result["execution_trace"] if event["node"] == "verify"]
        return self.result["status"]

    def test_condition_repair_changes_claim_without_retrieval(self):
        def generate(data):
            draft = MockModel().generate(data)
            if "repair" in data:
                self.assertEqual(data["repair"][0]["kind"], "missing_condition")
                self.assertIn("health and safety", data["repair"][0]["reason"])
                draft["claims"][0]["text"] = "仅在涉及健康安全时，提供者应进行评估。"
            return draft

        model = MockModel(generate=generate, verify=lambda d: MockModel().verify(d)
                          if "健康安全" in d["claim"] else rejected("missing_condition"))
        row = dict(chunk(), text="Providers shall perform an assessment only for health and safety.")
        self.assertEqual(self.run_agent(model, [row]), "answered")
        self.assertEqual(self.nodes[-5:], ["generate", "verify", "generate", "verify", "finalize"])
        self.assertEqual(self.result["retriever_calls"], 1)

    def test_invalid_pointer_gets_binding_instructions(self):
        def generate(data):
            draft = MockModel().generate(data)
            if "repair" not in data:
                draft["claims"][0]["citations"][0]["excerpt_id"] = "bad"
            else:
                self.assertEqual(data["repair"][0]["invalid_pointer"]["excerpt_id"], "bad")
                self.assertEqual(data["valid_pointers"], {"c1": ["e1"]})
            return draft

        model = MockModel(generate=generate)
        self.assertEqual(self.run_agent(model), "answered")
        self.assertEqual(len(model.inputs["verify"]), 1)
        self.assertEqual(self.plans[0]["issues"][0]["kind"], "binding")

    def test_cross_reference_restores_graded_target_and_rebinds(self):
        source = dict(chunk("source", "111", "4"), text="Providers shall comply with Article 50(2) by December.")
        target = dict(chunk("target", "50", "2"), text="Providers shall mark outputs.")
        def generate(data):
            draft = MockModel().generate(data)
            claim = draft["claims"][0]
            claim["text"] = "第50条第2款要求提供者标记输出。"
            if "repair" in data:
                claim["citations"][0]["chunk_id"] = "c2"
            return draft

        model = MockModel(generate=generate,
                          coverage=lambda d: dict(MockModel().coverage(d), supporting_chunk_ids=["c1"]),
                          verify=lambda d: dict(rejected("other"), reference_use="independent_assertion")
                          if "cross_references" in d else MockModel().verify(d))
        self.assertEqual(self.run_agent(model, [source, target]), "answered")
        self.assertEqual(self.plans[0]["action"], "restore")
        self.assertEqual(self.plans[0]["issues"][0]["kind"], "cross_reference")
        self.assertEqual([len(d["evidence"]) for d in model.inputs["generate"]], [1, 2])
        self.assertEqual(self.result["citations"][0]["chunk_id"], "target")
        self.assertEqual(self.result["retriever_calls"], 1)

    def test_gap_routes_to_existing_correction_then_checks_fresh_support(self):
        def generate(data):
            draft = MockModel().generate(data)
            draft["claims"][0]["citations"][0]["chunk_id"] = next(
                (row["chunk_id"] for row in data["evidence"] if row["article"] == "7"), "c1")
            return draft
        model = MockModel(generate=generate, verify=lambda d: rejected("missing_evidence")
                          if d["citations"][0]["article"] == "6" else MockModel().verify(d))
        self.assertEqual(self.run_agent(model, [chunk()], [chunk("b", "7")]), "answered")
        self.assertEqual(self.nodes[-8:], ["verify", "correct", "retrieve", "grade", "coverage",
                                          "generate", "verify", "finalize"])
        self.assertIn("health", model.inputs["rewrite"][0]["coverage"]["missing_information"])
        self.assertEqual(self.result["retriever_calls"], 2)
        self.assertEqual(self.result["generation_attempts"], 2)

    def test_search_stops_if_selection_or_support_does_not_improve(self):
        for second in ([chunk()], [chunk("b", "7")]):
            model = MockModel(verify=lambda _: rejected("missing_evidence"),
                              coverage=lambda d: dict(MockModel().coverage(d), supporting_chunk_ids=[
                                  row["chunk_id"] for row in d["evidence"] if row["article"] == "6"]))
            self.assertEqual(self.run_agent(model, [chunk()], second), "verification_failed")
            self.assertEqual(len(model.inputs["generate"]), 1)
            self.assertEqual(len(model.inputs["grade"]), 1 if second[0]["chunk_id"] == "a" else 2)
            self.assertEqual(self.result["recovery"]["reason"],
                             "no_new_selection" if second[0]["chunk_id"] == "a" else "no_new_support")
            self.assertIn("证据不足", self.result["answer"])
            self.assertFalse(self.result["claims"] or self.result["citations"])

    def test_no_retry_outside_corpus_or_without_budget(self):
        for kind, config, strategy in [
            ("outside_corpus", {}, "E"), ("missing_evidence", {"max_rewrites": 0}, "E"),
            ("missing_evidence", {"max_retriever_calls": 1}, "E"), ("missing_evidence", {}, "C"),
            ("missing_evidence", {"max_rounds": 1}, "E"), ("missing_condition", {"max_generation_attempts": 1}, "E")
        ]:
            with self.subTest(kind=kind, config=config, strategy=strategy):
                model = MockModel(verify=lambda _: rejected(kind))
                self.assertEqual(self.run_agent(model, config=AgentConfig(**config), strategy=strategy),
                                 "verification_failed")
                self.assertEqual(self.plans[0]["action"], "stop")
                self.assertEqual(self.result["generation_attempts"], 1)
                self.assertNotIn("correct", self.nodes)

    def test_identical_repair_stops_before_duplicate_assessment(self):
        model = MockModel(verify=lambda _: rejected("missing_condition"))
        self.assertEqual(self.run_agent(model, config=AgentConfig(max_generation_attempts=4)), "verification_failed")
        self.assertEqual(len(model.inputs["verify"]), 1)
        self.assertEqual(len(model.inputs["generate"]), 2)
        self.assertEqual(self.plans[-1]["reason"], "repeated_draft")

    def test_verification_schema_error_cannot_reenter_previous_recovery(self):
        def generate(data):
            draft = MockModel().generate(data)
            if "repair" in data:
                draft["claims"][0]["text"] = "重新核对后的主张。"
            return draft

        model = MockModel(generate=generate, verify=lambda d: {} if "重新" in d["claim"]
                          else rejected("missing_condition"))
        self.assertEqual(self.run_agent(model), "verification_failed")
        self.assertEqual(self.result["generation_attempts"], 2)
        self.assertEqual(self.plans[-1]["reason"], "model_error")
