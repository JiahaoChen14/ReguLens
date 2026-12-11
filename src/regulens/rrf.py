"""Reciprocal Rank Fusion with per-channel provenance."""
from dataclasses import dataclass
from itertools import zip_longest

from .retrieval_config import positive
from .retrieval_data import IndexStateError


def interleave(streams):
    return (row for group in zip_longest(*streams) for row in group if row is not None)


@dataclass
class Candidate:
    chunk: dict
    dense_rank: int | None = None
    dense_score: float | None = None
    bm25_rank: int | None = None
    bm25_score: float | None = None
    rrf_rank: int | None = None
    rrf_score: float | None = None
    reranker_score: float | None = None


def fuse(dense_hits, bm25_hits, k):
    positive(k, "rrf_k")
    merged = {}
    for method, hits in (("dense", dense_hits), ("bm25", bm25_hits)):
        seen = set()
        for rank, (chunk, score) in enumerate(hits, 1):
            chunk_id = chunk["chunk_id"]
            if chunk_id in seen:
                continue
            seen.add(chunk_id)
            entry = merged.setdefault(chunk_id, Candidate(chunk))
            if entry.chunk != chunk:
                raise IndexStateError(f"Retrieval indexes disagree on payload for {chunk_id}")
            if method == "dense":
                entry.dense_rank, entry.dense_score = rank, score
            else:
                entry.bm25_rank, entry.bm25_score = rank, score

    for entry in merged.values():
        entry.rrf_score = sum(1 / (k + rank) for rank in (entry.dense_rank, entry.bm25_rank)
                              if rank is not None)
    ranking = sorted(merged.values(), key=lambda entry: (-entry.rrf_score, entry.chunk["chunk_id"]))
    for rank, entry in enumerate(ranking, 1):
        entry.rrf_rank = rank
    return ranking
