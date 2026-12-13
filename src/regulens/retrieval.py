"""Stable English knowledge-base retrieval API for Stage 04."""
from functools import cached_property
from threading import RLock
from time import perf_counter

from .bm25 import BM25Index
from .dense import DenseIndex, Embedder
from . import dual_retrieval
from .reranker import Reranker
from .retrieval_config import load_retrieval_config, positive
from .retrieval_data import Corpus, filters
from .retrieval_models import CudaModels
from .retrieval_targets import question_targets
from .rrf import Candidate, fuse
from .structural_chunks import StructuralCorpus, structural_index_config

MODES = ("dense", "bm25", "hybrid", "hybrid_rerank")
SCORE_FIELDS = {"dense": "dense_score", "bm25": "bm25_score",
                "hybrid": "rrf_score", "hybrid_rerank": "reranker_score"}


def _query(value, fallback, field):
    value = fallback if value is None else value
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} requires a non-empty query")
    return value


class Retriever:
    """Pin one Stage 02 snapshot and lazily open each requested index."""

    def __init__(self, config=None):
        self.config = config if config is not None else load_retrieval_config()
        self.corpus = (Corpus.pinned(self.config.replay_snapshot)
                       if self.config.replay_snapshot else Corpus.active())
        self._models = CudaModels()
        self._lock = RLock()
        self._closed = False

    @cached_property
    def _dense(self):
        return DenseIndex(self.config, self.corpus, Embedder(self._models, self.config.embedding))

    @cached_property
    def _bm25(self):
        return BM25Index.load(self.config, self.corpus)

    @cached_property
    def _reranker(self):
        return Reranker(self._models, self.config.reranker)

    @cached_property
    def _structural_corpus(self):
        return StructuralCorpus(self.corpus, self.config)

    @cached_property
    def _structural_dense(self):
        return DenseIndex(structural_index_config(self.config), self._structural_corpus, self._dense.embedder)

    @cached_property
    def _structural_bm25(self):
        return BM25Index.load(structural_index_config(self.config), self._structural_corpus)

    def validate_indexes(self):
        """Open and validate all indexes needed by hybrid retrieval before inference."""
        with self._lock:
            if self._closed:
                raise RuntimeError("Retriever is closed")
            indexes = [self._dense.manifest["physical_collection"]]
            _ = self._bm25
            if self.config.structural.enabled:
                indexes.append(self._structural_dense.manifest["physical_collection"])
                _ = self._structural_bm25
            return indexes

    def retrieve_objectives(self, question, targets, *, top_k=10, metrics=None):
        """Search the active indexes with the caller's current objective queries."""
        with self._lock:
            if self._closed:
                raise RuntimeError("Retriever is closed")
            bilingual = (self.config.target_planner == "bilingual"
                         and all("target" in request for request in targets.values()))
            hits, trace = dual_retrieval.search(
                self, question, targets, {}, positive(top_k, "top_k"),
                global_lane=not (bilingual and targets), include_structural=self.config.structural.enabled,
            )
        if metrics is not None:
            metrics.update(trace)
        return hits

    def retrieve(
        self, query: str | None = None, *, dense_query: str | None = None,
        sparse_query: str | None = None, rerank_query: str | None = None,
        retrieval_mode: str = "hybrid_rerank", top_k: int | None = None,
        article_filter: str | int | None = None,
        metadata_filter: dict[str, str | int] | None = None, metrics: dict | None = None,
    ) -> list[dict]:
        """Retrieve results with both raw channel ranks and final scores."""
        if retrieval_mode not in MODES:
            raise ValueError(f"Unknown retrieval_mode: {retrieval_mode!r}. Expected {', '.join(MODES)}")
        limit = self.config.top_k if top_k is None else positive(top_k, "top_k")
        selected = filters(article_filter, metadata_filter)
        dense_text = _query(dense_query, query, "dense_query") if retrieval_mode != "bm25" else None
        sparse_text = _query(sparse_query, query, "sparse_query") if retrieval_mode != "dense" else None
        rerank_text = _query(rerank_query, query, "rerank_query") if retrieval_mode == "hybrid_rerank" else None

        started = perf_counter()
        stats = {"query": query, "dense_query": dense_text, "sparse_query": sparse_text,
                 "rerank_query": rerank_text, "filters": selected}
        if self.config.structural.enabled and retrieval_mode in {"hybrid", "hybrid_rerank"}:
            original = query or rerank_text or dense_text
            explicit = any(value is not None for value in (dense_query, sparse_query, rerank_query))
            targets = ({"query": dict(dense_query=dense_text, sparse_query=sparse_text,
                                      rerank_query=rerank_text)} if explicit else
                       {f"q{i}": dict(dense_query=target, sparse_query=target, rerank_query=target)
                        for i, target in enumerate(question_targets(original), 1)})
            with self._lock:
                if self._closed:
                    raise RuntimeError("Retriever is closed")
                results, trace = dual_retrieval.search(
                    self, original, targets, selected, limit, rerank=rerank_text is not None,
                    global_lane=not explicit,
                )
            if metrics is not None:
                metrics.clear()
                metrics.update(stats, **trace, total_ms=(perf_counter() - started) * 1000)
            return results
        with self._lock:
            if self._closed:
                raise RuntimeError("Retriever is closed")
            ranking = self._rank(retrieval_mode, dense_text, sparse_text, rerank_text, selected, limit, stats)
        results = []
        for rank, entry in enumerate(ranking[:limit], 1):
            values = vars(entry)
            results.append({
                **entry.chunk,
                **{key: value for key, value in values.items() if key != "chunk"},
                "rank": rank, "retrieval_method": retrieval_mode,
                "retrieval_score": values[SCORE_FIELDS[retrieval_mode]],
            })
        if metrics is not None:
            stats["total_ms"] = (perf_counter() - started) * 1000
            metrics.clear()
            metrics.update(stats)
        return results

    def _rank(self, mode, dense_query, sparse_query, rerank_query, selected, limit, stats):
        dense_hits, sparse_hits = [], []
        if dense_query is not None:
            dense_limit = limit if mode == "dense" else self.config.dense_top_k
            dense_hits = self._dense.search(dense_query, dense_limit, selected, stats)
        if sparse_query is not None:
            sparse_limit = limit if mode == "bm25" else self.config.bm25_top_k
            start = perf_counter()
            sparse_hits = self._bm25.search(sparse_query, sparse_limit, selected)
            stats["bm25_ms"] = (perf_counter() - start) * 1000

        if mode == "dense":
            return [Candidate(chunk, dense_rank=rank, dense_score=score)
                    for rank, (chunk, score) in enumerate(dense_hits, 1)]
        if mode == "bm25":
            return [Candidate(chunk, bm25_rank=rank, bm25_score=score)
                    for rank, (chunk, score) in enumerate(sparse_hits, 1)]
        start = perf_counter()
        ranking = fuse(dense_hits, sparse_hits, self.config.rrf_k)
        stats["rrf_ms"] = (perf_counter() - start) * 1000
        stats["fused_candidate_count"] = len(ranking)
        if mode == "hybrid_rerank":
            ranking = self._reranker.rerank(rerank_query, ranking, stats)
        return ranking

    def close(self):
        with self._lock:
            for name in ("_dense", "_structural_dense"):
                dense = self.__dict__.get(name)
                if dense is not None:
                    dense.close()
            self._models.close()
            self._closed = True

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        self.close()
