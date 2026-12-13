"""Structured model responses and the JSON-compatible LangGraph state."""
from typing import Literal, NotRequired, TypedDict

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


TaskType = Literal["Single-hop", "Multi-hop", "Unclear"]
GradeStatus = Literal["Relevant", "Partially Relevant", "Irrelevant", "Insufficient Evidence"]
CoverageStatus = Literal["Covered", "Partially Covered", "Missing", "Conflicting", "Unanswerable"]


class Location(Schema):
    kind: Literal["article", "paragraph", "annex", "definition", "recital"]
    number: str
    article: str | None = None
    point: str | None = None
    subpoint: str | None = None
    instrument: str | None = None


class Understanding(Schema):
    intent: str
    needs_regulation: bool
    multiple_goals: bool
    cross_reference: bool


class Queries(Schema):
    english_semantic_query: str = Field(min_length=1)
    sparse_query: str = Field(min_length=1)
    rerank_query: str = Field(min_length=1)


class ResearchObjective(Schema):
    subquery_id: str = Field(pattern=r"^q[1-9][0-9]*$")
    question: str = Field(min_length=1)
    purpose: str = Field(min_length=1)
    dependencies: list[str]
    expected_evidence: str = Field(min_length=1)


class SubQuery(ResearchObjective):
    dense_query: str = ""
    sparse_query: str = ""
    rerank_query: str = ""
    english_semantic_query: str = ""
    status: Literal["pending", "searched", "covered", "incomplete", "blocked"] = "pending"


class Plan(Schema):
    task_type: TaskType
    sub_queries: list[ResearchObjective] = Field(min_length=1, max_length=6)

    @model_validator(mode="after")
    def valid_dependencies(self):
        if self.task_type == "Unclear" and len(self.sub_queries) != 1:
            raise ValueError("An unclear plan must identify one clarification objective")
        if self.task_type != "Unclear":
            self.task_type = "Multi-hop" if len(self.sub_queries) > 1 else "Single-hop"
        seen = set()
        for query in self.sub_queries:
            if query.subquery_id in seen or not set(query.dependencies) <= seen:
                raise ValueError("Use unique IDs and list each dependency before its dependent")
            if len(set(query.dependencies)) != len(query.dependencies):
                raise ValueError("Dependencies must be unique")
            seen.add(query.subquery_id)
        return self


class Grading(Schema):
    chunk_id: str
    relevance: GradeStatus


class GradeReport(Schema):
    grades: list[Grading]


class ConditionSpan(Schema):
    chunk_id: str
    span: str


class EvidenceCoverage(Schema):
    condition_spans: list[ConditionSpan] = Field(default_factory=list)
    subquery_id: str
    supporting_chunk_ids: list[str]
    missing_information: str
    coverage_status: CoverageStatus
    reasoning: str


class Citation(Schema):
    chunk_id: str
    article: str | None
    paragraph: str | None
    annex: str | None
    recital: str | None
    celex: str
    document_version: str
    quote: str = Field(min_length=1)


ClaimSection = Literal["问题分析", "相关法律条款", "适用条件", "主要义务", "跨条款关系", "待确认事项"]


class ClaimText(Schema):
    section: ClaimSection
    kind: Literal["法规规定", "分析推论"]
    text: str = Field(min_length=1)
    subquery_ids: list[str] = Field(min_length=1)


class EvidencePointer(Schema):
    chunk_id: str
    excerpt_id: str


class DraftClaim(ClaimText):
    citations: list[EvidencePointer] = Field(min_length=1)


class AnswerClaim(ClaimText):
    citations: list[Citation] = Field(min_length=1)

    @property
    def evidence_chunk_ids(self):
        return list(dict.fromkeys(c.chunk_id for c in self.citations))


class AnswerDraft(Schema):
    claims: list[DraftClaim] = Field(min_length=1, max_length=10)


ScopeRole = Literal["direct", "necessary", "independent", "mixed", "unclear"]


class EvidenceSupport(Schema):
    scope_role: ScopeRole | None = None
    supported: bool
    reasoning: str
    failure_kind: Literal["binding", "cross_reference", "missing_evidence", "missing_condition",
                          "outside_corpus", "other"] = "other"


class AgentState(TypedDict):
    original_question: str
    input_language: Literal["zh", "en"]
    intent: str
    task_type: TaskType
    sub_queries: list[dict]
    explicit_locations: list[dict]
    needs_regulation: bool
    cross_reference: bool
    dense_query: str
    sparse_query: str
    rerank_query: str
    rewrite_count: int
    retrieval_round: int
    retriever_calls: int
    retrieved_chunks: list[dict]
    merged_chunks: list[dict]
    graded_chunks: list[dict]
    coverage_assessments: list[dict]
    coverage_keys: NotRequired[dict]
    coverage_reused: NotRequired[list[str]]
    cross_reference_chunks: list[dict]
    claims: list[dict]
    answer: str
    citations: list[dict]
    verification_result: dict
    recovery: NotRequired[dict]
    execution_trace: list[dict]
    status: str
    llm_calls: int
    token_usage: dict
    generation_attempts: int
    work: list[str]
    strategy: str
    retrieval_only: bool
    corrections: dict[str, int]
    rewrite_decisions: NotRequired[list[dict]]
    pending_queries: list[dict]
    target_planning: NotRequired[dict]
    evidence_selection: NotRequired[dict]
    error: NotRequired[dict]
