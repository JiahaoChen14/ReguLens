"""Workflow budgets and compatibility names for historical captures."""
from dataclasses import dataclass, replace

from .reranker import QUERY_MODES

WORKFLOWS = {"planned": "C", "corrective": "D", "cross-reference": "E"}
PROFILES = ("bilingual-recovery", "configured")


def bilingual_recovery(config):
    return replace(config, target_planner="bilingual", evidence_recovery=True,
                   structural=replace(config.structural, enabled=True, ce_query_mode="target_query"))


STRATEGIES = ("A", "B", "C", "D", "E")


@dataclass(frozen=True)
class AgentConfig:
    top_k: int = 10
    article_cap: int = 3
    max_rewrites: int = 2
    max_rounds: int = 6
    max_queries_per_round: int = 4
    max_retriever_calls: int = 10
    max_cross_depth: int = 2
    max_cross_chunks: int = 6
    max_chunks_per_reference: int = 2
    max_generation_attempts: int = 2

    ce_query_mode: str = "target_query"

    def __post_init__(self):
        if self.ce_query_mode not in QUERY_MODES:
            raise ValueError("Invalid CE query mode")
        for key, value in vars(self).items():
            if key == "ce_query_mode":
                continue
            minimum = 0 if key in {"max_rewrites", "max_cross_depth", "max_cross_chunks"} else 1
            if type(value) is not int or not minimum <= value <= 32:
                raise ValueError(f"Invalid budget {key}")
        if self.max_rewrites > 2:
            raise ValueError("At most two rewrite rounds are allowed")
