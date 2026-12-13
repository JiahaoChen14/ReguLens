import hashlib
import json
import unittest

from contract import score


def as_bytes(**fields):
    return json.dumps(fields, sort_keys=True).encode()


task = as_bytes(
    protocol="12.3-v2",
    case_id="fixture",
    track="ZH",
    split="dev",
    legal_version="fixture",
    dataset_sha256="0" * 64,
    observation_sha256="1" * 64,
    question="Q",
    question_en="Q",
    reference_answer_en="A",
    reference_answer_zh="答",
    revision=None,
    gold_claims={"g": "A"},
    gold_evidence={"g": [["s"]]},
    official_english={"s": "A"},
    agent_answer="A",
    agent_claims={"c": "A"},
    agent_citations={"c:1": "A"},
    generation_context=None,
    attempt_id=None,
    actual_answer_language="en",
    trace_checkpoints={},
)
key = hashlib.sha256(task).hexdigest()
det = as_bytes(task_sha256=key, citation_valid={"c:1": True}, metrics={"recall": 1.0})
claim = dict(
    matched_gold_claims=["g"],
    judgment="Fully Supported",
    completeness="full",
    contradiction=False,
    citation_support=True,
    context_support=True,
    unsupported_content=[],
    explanation="fixture",
    supporting_evidence_ids=["s"],
    confidence=1.0,
    needs_expert_review=False,
)
review = dict(
    task_sha256=key,
    reviewer="fixture",
    rubric_version="12.3-v2",
    status="complete",
    claims={"c": claim},
    gold={"g": claim},
    pair_support={"c:1": True},
    workflow={},
)


class ContractTest(unittest.TestCase):
    def test_replay(self):
        result = score(task, det, as_bytes(**review))
        self.assertEqual(result, score(task, det, as_bytes(**review)))
        self.assertEqual(result["claim_coverage"], 1)
        self.assertIsNone(result["faithfulness"])

    def test_missing(self):
        for data in [
            None,
            as_bytes(**dict(review, status="failed")),
            as_bytes(
                **dict(review, claims={"c": dict(claim, needs_expert_review=True)})
            ),
        ]:
            result = score(task, det, data)
            self.assertIsNone(result["legal_correctness"])
            self.assertEqual(result["citation_validity"], 1)

    def test_reject(self):
        for changes in [
            dict(task_sha256="bad"),
            dict(claims={}),
            dict(gold={"g": dict(claim, supporting_evidence_ids=["unknown"])}),
        ]:
            with self.assertRaises(ValueError):
                score(task, det, as_bytes(**dict(review, **changes)))

    def test_partial(self):
        partial = dict(claim, judgment="Partially Supported", completeness="partial")
        result = score(task, det, as_bytes(**dict(review, gold={"g": partial})))
        self.assertEqual((result["claim_coverage"], result["completeness"]), (0, 0.5))


if __name__ == "__main__":
    unittest.main()
