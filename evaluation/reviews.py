"""Independent human labels bound to the exact observed run."""

from typing import Literal

from pydantic import Field

from .dataset import Record, Text
from .metrics import SUPPORT, citation_facts, ratio


CoverageLabel = Literal["Covered", "Partially Covered", "Missing", "Conflicting", "Unanswerable"]
SupportLabel = Literal["Supported", "Partially Supported", "Unsupported", "Contradicted"]


class CoverageReview(Record):
    subquery_id: Text
    trace_index: int = Field(ge=0)
    supporting_chunk_ids: list[Text]
    missing_information: str
    expected_coverage: CoverageLabel
    reasoning: Text


class ExpandedQueryReview(Record):
    batch_index: int = Field(ge=0)
    legal_terms_accurate: bool
    meaning_preserved: bool
    english_search_quality: bool
    reasoning: Text


class PairReview(Record):
    claim: int = Field(ge=1)
    citation: int = Field(ge=1)
    support: SupportLabel
    reasoning: Text


class ClaimReview(Record):
    claim: int = Field(ge=1)
    legally_correct: bool
    supported_by_citations: bool
    faithful_to_context: bool
    reasoning: Text


class GoldRelation(Record):
    gold_claim_id: Text
    group_id: Text
    claim: int = Field(ge=1)
    citations: list[int] = Field(min_length=1)
    reasoning: Text


class AnswerReview(Record):
    claims: list[ClaimReview]
    complete_gold_claim_ids: list[Text]
    relations: list[GoldRelation]
    citation_pairs: list[PairReview]


class RefusalReview(Record):
    states_insufficiency: bool
    identifies_missing_evidence: bool
    avoids_unverified_claims: bool
    avoids_external_guessing: bool
    reasoning: Text


class CaseReview(Record):
    reviewer: Text
    date: Text
    objective_matches: dict[str, str] | None = None
    planning_reasoning: Text | None = None
    coverage: list[CoverageReview] = Field(default_factory=list)
    expansion: list[ExpandedQueryReview] = Field(default_factory=list)
    answer: AnswerReview | None = None
    refusal: RefusalReview | None = None
    bad_case_labels: list[Text] = Field(default_factory=list)


class RunReviews(Record):
    raw_run_sha256: Text
    cases: dict[str, CaseReview]


def coverage_pairs(review, trace):
    seen = set()
    for item in review.coverage:
        key = item.trace_index, item.subquery_id
        if key in seen or item.trace_index >= len(trace):
            raise ValueError("Coverage review must identify a unique, existing checkpoint")
        seen.add(key)
        event = trace[item.trace_index]
        trace_prefix = trace[:item.trace_index + 1]
        contexts = next((node["merged_chunk_ids"] for node in reversed(trace_prefix)
                         if "merged_chunk_ids" in node), [])
        if ("coverage_assessments" not in event or event["node"] != "coverage"
                or not set(item.supporting_chunk_ids) <= set(contexts)):
            raise ValueError("Coverage review refers to evidence outside the checkpoint")
        actual = {row["subquery_id"]: row["coverage_status"] for row in event["coverage_assessments"]}
        if item.subquery_id not in actual and item.subquery_id not in {
            q["subquery_id"] for node in trace_prefix for q in node.get("sub_queries", [])
        }:
            raise ValueError("Coverage review identifies an unknown objective")
        yield {**item.model_dump(), "actual_coverage": actual.get(item.subquery_id, "Not assessed")}


def answer_scores(case, state, chunks, review):
    gold = {claim.claim_id: claim for claim in case.expected_claims}
    claim_ids = set(range(1, len(state["claims"]) + 1))
    assessed_claims = [line.claim for line in review.claims]
    if set(assessed_claims) != claim_ids or len(assessed_claims) != len(claim_ids):
        raise ValueError("Review must assess every published claim once")
    complete = set(review.complete_gold_claim_ids)
    if not complete <= gold.keys():
        raise ValueError("Answer review uses an unknown Gold claim")
    actual_pairs = {(row["claim"], row["citation"]): row for row in citation_facts(state, chunks)}
    reviewed_pairs = {(row.claim, row.citation): row for row in review.citation_pairs}
    if reviewed_pairs.keys() != actual_pairs.keys() or len(reviewed_pairs) != len(review.citation_pairs):
        raise ValueError("Review must assess every emitted claim-citation pair once")
    expected = {(cid, gid) for cid, claim in gold.items() for gid in claim.evidence_group_ids}
    confirmed = set()
    for relation in review.relations:
        key = relation.gold_claim_id, relation.group_id
        cites = [(relation.claim, index) for index in relation.citations]
        if (key not in expected or relation.gold_claim_id not in complete
                or any(pair not in reviewed_pairs or not actual_pairs[pair]["correct"]
                       or reviewed_pairs[pair].support in {"Unsupported", "Contradicted"} for pair in cites)):
            raise ValueError("Confirmed relation must point to a covered Gold claim and valid supporting citations")
        confirmed.add(key)
    count = len(claim_ids)
    pairs = len(actual_pairs)
    supported = sum(row.support == "Supported" for row in reviewed_pairs.values())
    scores = {
        "answer_correctness": ratio(sum(row.legally_correct for row in review.claims), count),
        "answer_completeness": ratio(len(complete), len(gold)),
        "claim_evidence_support": ratio(sum(row.supported_by_citations for row in review.claims), count),
        "unsupported_claim_rate": ratio(sum(not row.supported_by_citations for row in review.claims), count),
        "answer_faithfulness": ratio(sum(row.faithful_to_context for row in review.claims), count),
        "citation_precision": ratio(supported, pairs),
        "citation_recall": ratio(len(confirmed), len(expected)),
        "citation_support_accuracy": ratio(supported, pairs),
    }
    scores.update({f"citation_{label.lower().replace(' ', '_')}_rate":
                   ratio(sum(row.support == label for row in reviewed_pairs.values()), pairs) for label in SUPPORT})
    return scores
