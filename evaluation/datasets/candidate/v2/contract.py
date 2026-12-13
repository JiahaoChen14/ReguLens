"""Candidate offline contract. No Agent, network, inference, or release permissions."""

import hashlib
import json
import sys
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Task(Record):
    protocol: Literal["12.3-v2"]
    case_id: str
    split: Literal["dev", "test"]
    track: Literal["ZH", "EN-to-ZH", "EN"]
    legal_version: str
    dataset_sha256: str = Field(pattern="^[a-f0-9]{64}$")
    observation_sha256: str = Field(pattern="^[a-f0-9]{64}$")
    question: str
    question_en: str
    reference_answer_en: str
    reference_answer_zh: str
    revision: dict[str, str] | None
    gold_claims: dict[str, str]
    gold_evidence: dict[str, list[list[str]]]
    official_english: dict[str, str]
    agent_answer: str
    agent_claims: dict[str, str]
    agent_citations: dict[str, str]
    generation_context: dict[str, str] | None
    attempt_id: str | None
    actual_answer_language: Literal["zh", "en", "mixed", "unknown"]
    trace_checkpoints: dict[str, dict]


class Claim(Record):
    matched_gold_claims: list[str]
    judgment: Literal[
        "Fully Supported",
        "Partially Supported",
        "Contradicted",
        "Missing",
        "Unverifiable",
    ]
    completeness: Literal["full", "partial", "missing"] | None
    contradiction: bool | None
    citation_support: bool | None
    context_support: bool | None
    unsupported_content: list[str]
    explanation: str = Field(min_length=1)
    supporting_evidence_ids: list[str]
    confidence: float = Field(ge=0, le=1)
    needs_expert_review: bool


class Review(Record):
    task_sha256: str
    reviewer: str
    rubric_version: Literal["12.3-v2"]
    status: Literal["complete", "failed", "uncertain"]
    claims: dict[str, Claim]
    gold: dict[str, Claim]
    pair_support: dict[str, bool | None]
    workflow: dict[str, dict]


class Deterministic(Record):
    task_sha256: str
    citation_valid: dict[str, bool]
    metrics: dict[str, float | None]


def ratio(values):
    values = list(values)
    if not values or None in values:
        return None
    return sum(values) / len(values)


def score(task_bytes, deterministic_bytes, review_bytes=None):
    task = Task.model_validate_json(task_bytes)
    det = Deterministic.model_validate_json(deterministic_bytes)
    key = hashlib.sha256(task_bytes).hexdigest()
    if (
        det.task_sha256 != key
        or det.citation_valid.keys() != task.agent_citations.keys()
    ):
        raise ValueError("deterministic binding")
    out = dict(
        deterministic=det.metrics,
        citation_validity=ratio(det.citation_valid.values()),
        semantic_status="missing",
        legal_correctness=None,
        claim_coverage=None,
        completeness=None,
        unsupported=None,
        contradiction=None,
        faithfulness=None,
        citation_precision=None,
    )
    if review_bytes is None:
        return out
    review = Review.model_validate_json(review_bytes)
    if review.task_sha256 != key:
        raise ValueError("review binding")
    out["semantic_status"] = review.status
    if review.status != "complete":
        return out
    if (
        review.claims.keys() != task.agent_claims.keys()
        or review.gold.keys() != task.gold_claims.keys()
        or review.pair_support.keys() != task.agent_citations.keys()
    ):
        raise ValueError("incomplete review IDs")
    claims = list(review.claims.values())
    gold = list(review.gold.values())
    for c in claims + gold:
        if (
            not set(c.matched_gold_claims) <= task.gold_claims.keys()
            or not set(c.supporting_evidence_ids) <= task.official_english.keys()
        ):
            raise ValueError("unknown source or claim")
        if c.needs_expert_review or c.judgment == "Unverifiable":
            out["semantic_status"] = "uncertain"
            return out
        if c.judgment == "Fully Supported" and not c.supporting_evidence_ids:
            raise ValueError("unsupported positive")
        if c.contradiction is not None and c.contradiction != (
            c.judgment == "Contradicted"
        ):
            raise ValueError("conflicting judgment")
    if any(c.judgment == "Missing" for c in claims):
        raise ValueError("Missing belongs to the gold axis")
    out.update(
        legal_correctness=ratio(c.judgment == "Fully Supported" for c in claims),
        claim_coverage=ratio(
            None if c.completeness is None else c.completeness == "full" for c in gold
        ),
        completeness=ratio(
            {None: None, "full": 1, "partial": 0.5, "missing": 0}[c.completeness]
            for c in gold
        ),
        unsupported=ratio(
            None if c.citation_support is None else not c.citation_support
            for c in claims
        ),
        contradiction=ratio(c.contradiction for c in claims),
        faithfulness=(
            ratio(c.context_support for c in claims)
            if task.generation_context
            else None
        ),
        citation_precision=ratio(
            None if x is None else x and det.citation_valid[k]
            for k, x in review.pair_support.items()
        ),
    )
    return out


if __name__ == "__main__":
    if len(sys.argv) == 1:
        print(
            json.dumps(
                {
                    c.__name__: c.model_json_schema()
                    for c in (Task, Review, Deterministic)
                },
                sort_keys=True,
                indent=2,
            )
        )
    else:
        print(
            json.dumps(
                score(*(Path(f).read_bytes() for f in sys.argv[1:])), sort_keys=True
            )
        )
