"""Versioned dataset contract and release checks."""

import json
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from regulens.knowledge_build import ROOT
from regulens.retrieval_data import Corpus, hash_file


UPSTREAM = ROOT / "data/evaluation/external/eu_ai_act_qa_bilingual"


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")


Text = Annotated[str, Field(min_length=1)]
EvidenceSet = Annotated[list[Text], Field(min_length=1)]
Split = Literal["dev", "test"]


class Release(Record):
    dataset_version: Text
    locked_test: Literal[True]
    sha256: str
    corpus: dict[str, str]
    upstream_sha256: dict[str, str]


Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class CaseRebinding(Record):
    original_case_sha256: Digest
    scoring_case_sha256: Digest
    reason: Text


class Rebinding(Record):
    source_observations_sha256: Digest
    scoring_dataset_sha256: Digest
    authorized_by: Text
    cases: dict[str, CaseRebinding] = Field(min_length=1)


class Review(Record):
    reviewer: Text
    date: Text
    independent_reviewer: Text | None = None
    adjudication: Text | None = None


class Evidence(Record):
    chunk_id: Text
    article: str | None
    paragraph: str | None
    annex: str | None
    point: str | None
    structure_path: Text
    source_xml_locator: Text
    source_url: Text
    celex: Text
    document_version: Text
    official_excerpt: Text


class Group(Record):
    group_id: Text
    role: Literal["required", "auxiliary"]
    reference: Text
    alternatives: Annotated[list[EvidenceSet], Field(min_length=1)]


class Claim(Record):
    claim_id: Text
    text: Text
    evidence_group_ids: EvidenceSet


class Objective(Record):
    subquery_id: Text
    purpose: Text
    dependencies: list[Text]
    expected_evidence: list[Text]
    required_claims: list[Text]


def index_by(rows, key):
    result = {getattr(row, key): row for row in rows}
    if len(result) != len(rows):
        raise ValueError(f"Duplicate {key}")
    return result


class Case(Record):
    question_id: Text
    question_group_id: Text
    upstream_question_id: Text
    question: Text
    query_language: Literal["zh", "en"]
    question_type: Text
    hop_type: Literal["Single-hop", "Multi-hop"]
    split: Split
    expected_subqueries: Annotated[list[Objective], Field(min_length=1)]
    expected_dependencies: list[tuple[str, str]]
    expected_chunk_ids: list[Text]
    expected_article_refs: list[Text]
    expected_evidence_groups: list[Group]
    expected_claims: list[Claim]
    reference_answer: Text
    required_facts: list[Text]
    answerable: bool
    refusal_reason: Text | None
    source_url: Text
    CELEX: Literal["02024R1689-20260727"]
    document_version: Literal["001.001.0"]
    temporal_scope: Text
    verification_status: Literal["Draft", "Human Verified", "Adjudicated"]
    review: Review | None
    confusion_notes: Text
    source_evidence: list[Evidence]
    diagnostic_tags: list[Text]

    @model_validator(mode="after")
    def check_links(self):
        groups = index_by(self.expected_evidence_groups, "group_id")
        claims = index_by(self.expected_claims, "claim_id")
        index_by(self.expected_subqueries, "subquery_id")
        excerpts = index_by(self.source_evidence, "chunk_id")
        required = {gid for gid, group in groups.items() if group.role == "required"}
        all_ids = {cid for group in groups.values() for alt in group.alternatives for cid in alt}
        gold_ids = {cid for gid in required for alt in groups[gid].alternatives for cid in alt}
        if all_ids != excerpts.keys() or gold_ids != set(self.expected_chunk_ids):
            raise ValueError("Evidence IDs and excerpts must agree with the evidence groups")
        if {g.reference for g in groups.values()} != set(self.expected_article_refs):
            raise ValueError("Reference list must agree with the evidence groups")
        if self.answerable != bool(claims) or self.answerable != bool(required):
            raise ValueError("Only answerable cases must have required evidence and claims")
        if self.answerable == bool(self.refusal_reason) or [c.text for c in claims.values()] != self.required_facts:
            raise ValueError("Refusal reason and required facts must agree with answerability")
        if {gid for claim in claims.values() for gid in claim.evidence_group_ids} != required:
            raise ValueError("Every required group must support a claim and vice versa")
        seen, edges, planned = set(), set(), set()
        for goal in self.expected_subqueries:
            if not set(goal.dependencies) <= seen or not set(goal.required_claims) <= claims.keys():
                raise ValueError("Invalid objective dependency or claim ID")
            expected = {gid for cid in goal.required_claims for gid in claims[cid].evidence_group_ids}
            if expected != set(goal.expected_evidence):
                raise ValueError("Objective evidence must agree with its claims")
            seen.add(goal.subquery_id)
            planned.update(goal.required_claims)
            edges.update((dep, goal.subquery_id) for dep in goal.dependencies)
        if edges != set(self.expected_dependencies) or planned != claims.keys():
            raise ValueError("Invalid dependency list or unplanned claim")
        if (self.hop_type == "Multi-hop") != (len(seen) > 1):
            raise ValueError("Hop type disagrees with research objectives")
        if self.verification_status != "Draft" and self.review is None:
            raise ValueError("Human verification requires reviewer and date")
        if self.verification_status == "Adjudicated" and (
            not self.review.independent_reviewer or self.review.independent_reviewer == self.review.reviewer
            or not self.review.adjudication
        ):
            raise ValueError("Adjudication requires an independent reviewer and decision")
        return self


def release_corpus(path: Path):
    """Historical validation/replay uses the exact release, never the live pointer."""
    release = Release.model_validate_json(path.with_suffix(".manifest.json").read_bytes())
    return Corpus.pinned(release.corpus["data_version"])


def load_dataset(path: Path, corpus, chunks):
    release = Release.model_validate_json(path.with_suffix(".manifest.json").read_bytes())
    if release.sha256 != hash_file(path) or release.corpus != corpus.identity:
        raise ValueError("Dataset manifest SHA-256 or pinned corpus mismatch")
    for name, digest in release.upstream_sha256.items():
        if name not in {"questions.json", "gold_mapping.json"} or hash_file(UPSTREAM / name) != digest:
            raise ValueError("Stage 03.2 source SHA-256 mismatch")
    cases = [Case.model_validate_json(line) for line in path.read_bytes().splitlines() if line.strip()]
    if not cases:
        raise ValueError("Empty dataset")
    index_by(cases, "question_id")
    paired, evidence_splits = {}, {}
    official_sources = {(row["celex"], row["document_version"], row["source_url"]) for row in chunks.values()}
    for case in cases:
        if (case.CELEX, case.document_version, case.source_url) not in official_sources:
            raise ValueError(f"Invalid case source in {case.question_id}")
        related = paired.setdefault(case.question_group_id, {})
        if case.query_language in related:
            raise ValueError(f"Repeated language track in {case.question_group_id}")
        if any(previous.split != case.split for previous in related.values()):
            raise ValueError(f"Bilingual split leakage in {case.question_group_id}")
        related[case.query_language] = case
        for chunk_id in case.expected_chunk_ids:
            if evidence_splits.setdefault(chunk_id, case.split) != case.split:
                raise ValueError(f"Required evidence is shared across splits: {chunk_id}")
        for evidence in case.source_evidence:
            original = chunks.get(evidence.chunk_id)
            fields = evidence.model_dump(exclude={"official_excerpt"})
            if (not original or any(original.get(k) != v for k, v in fields.items())
                    or not evidence.official_excerpt.strip() or evidence.official_excerpt not in original["text"]):
                raise ValueError(f"Invalid official evidence in {case.question_id}: {evidence.chunk_id}")
    return release, cases


def select_cases(cases, split, capture=False, question_ids=(), diagnostic=None):
    if len(question_ids) != len(set(question_ids)):
        raise ValueError("Duplicate requested question ID")
    if capture and split == "test":
        raise ValueError("Draft capture is limited to the development split")
    selected = [case for case in cases if case.split == split
                and (not question_ids or case.question_id in question_ids)
                and (not diagnostic or diagnostic in case.diagnostic_tags)]
    if not selected or set(question_ids) - {case.question_id for case in selected}:
        raise ValueError("No eligible cases, or requested IDs do not belong to the selected split and diagnostic")
    if not capture and any(case.verification_status == "Draft" for case in selected):
        raise ValueError("Formal scoring requires Human Verified or Adjudicated cases")
    return selected
