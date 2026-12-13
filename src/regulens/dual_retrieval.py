"""Shared candidate pool and objective-local reranking for the two evidence indexes."""
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

from .reranker import ce_query
from .rrf import fuse, interleave
from .structural_chunks import token_count, tokenizer_at

CANDIDATE_K = 100
CE_K = 20
FINAL_K = 10
BODY_TOKENS = 4096


def atomic_ids(row):
    return row.get("atomic_chunk_ids", [row["chunk_id"]])


def _contains(row, atom):
    return (row["document_id"] == atom["document_id"] and row["source_file"] == atom["source_file"]
            and set(atomic_ids(atom)) <= set(atomic_ids(row))
            and set(atom["source_segment_ids"]) <= set(row["source_segment_ids"]))


def _candidate_pool(lanes):
    order = {}
    sources = defaultdict(list)
    for name, objective, entry in interleave(lanes):
        cid = entry.chunk["chunk_id"]
        order.setdefault(cid, entry)
        sources[cid].append({"index": name, "objective": objective,
                             **{key: val for key, val in vars(entry).items() if key != "chunk"}})

    # A structural passage can represent a contained atom when both reach the
    # candidate window. A low-ranked structural hit cannot expand an atomic hit.
    window = list(order.values())[:CANDIDATE_K]
    preferred = {}
    containers = defaultdict(list)
    for entry in window:
        row = entry.chunk
        if len(atomic_ids(row)) <= 1:
            continue
        for cid in atomic_ids(row):
            containers[cid].append(row)
            if cid in order and _contains(row, order[cid].chunk):
                preferred.setdefault(cid, row["chunk_id"])
    # Identical singleton passages keep the atomic ID where available.
    for entry in order.values():
        row = entry.chunk
        if len(ids := row.get("atomic_chunk_ids", ())) != 1:
            continue
        if ids[0] in order and _contains(row, order[ids[0]].chunk):
            preferred[row["chunk_id"]] = preferred.get(ids[0], ids[0])
        elif parent := next((item for item in containers[ids[0]] if _contains(item, row)), None):
            preferred[row["chunk_id"]] = parent["chunk_id"]

    collapsed = {}
    origins = defaultdict(list)
    for cid in order:
        representative = preferred.get(cid, cid)
        collapsed.setdefault(representative, order[representative])
        origins[representative].extend(sources[cid])
    pool = []
    covered, singles = set(), set()
    for cid, entry in collapsed.items():
        ids = set(atomic_ids(entry.chunk))
        if ids <= covered or (len(ids) > 1 and singles.intersection(ids)):
            continue
        covered.update(ids)
        if len(ids) == 1:
            singles.update(ids)
        rank = len(pool) + 1
        index = "structural" if "atomic_chunk_ids" in entry.chunk else "atomic"
        row = dict(entry.chunk, candidate_rank=rank, source_index=index, index_sources=origins[cid])
        pool.append(replace(entry, chunk=row, rrf_rank=rank))
        if len(pool) == CANDIDATE_K:
            break
    return pool


def select_evidence(rows, tokenizer, top_k, *, metrics=None):
    kept = []
    seen = set()
    tokens = 0
    blocked = None
    for row in rows:
        ids = set(atomic_ids(row))
        if ids <= seen:
            continue
        cost = token_count(tokenizer, row["text"])
        # Separate Agent rounds can contribute a singleton before its structural
        # passage arrives. Count and present the larger passage only once.
        contained = [(previous, previous_cost) for previous, previous_cost in kept
                     if len(atomic_ids(previous)) == 1 and _contains(row, previous)]
        total = tokens + cost - sum(previous_cost for _, previous_cost in contained)
        if total > BODY_TOKENS:
            blocked = row["chunk_id"]
            break
        seen.update(ids)
        kept = [pair for pair in kept if pair not in contained]
        kept.append((row, cost))
        tokens = total
        if len(kept) == min(top_k, FINAL_K):
            break
    final = [row for row, _ in kept]
    if metrics is not None:
        metrics.update(mode="prefix", body_tokens=tokens, token_blocked_ids=[blocked] if blocked else [],
                       stop_reason="tokens" if blocked else "count" if len(final) == min(top_k, FINAL_K) else "end")
    return final, tokens


def select_covered_evidence(rows, tokenizer, top_k, *, metrics=None, reserved=(), preferred=()):
    """Choose distinct atoms using local CE rank and diminishing coverage gain."""
    # Previously selected support already fit this budget together. Keep it
    # inside the same atom/token accounting even if new lanes push it past CE_K.
    reserved = set(reserved)
    preferred = set(preferred)
    protected = reserved | preferred
    remaining = []
    for position, row in enumerate(rows, 1):
        if position > CE_K and row["chunk_id"] not in protected:
            continue
        links = [(source.get("rank", 1), source["subquery_id"]) for source in row["retrieval_sources"]]
        best = min((rank for rank, _ in links), default=CE_K)
        objectives = {goal for rank, goal in links if rank == best}
        # Treat an article or top-level Annex point as a soft diversity unit.
        unit = (row["document_id"], row.get("article") or row.get("annex") or row["chunk_id"],
                row.get("point") if row.get("annex") else None)
        remaining.append((position, row, best, objectives, unit, set(atomic_ids(row)),
                          token_count(tokenizer, row["text"])))

    final, choices, blocked = [], [], []
    goals, units = Counter(), Counter()
    seen = set()
    tokens = 0
    while remaining and len(final) < min(top_k, FINAL_K):
        def priority(item):
            position, row, rank, objectives, unit, atoms, cost = item
            covered = min((goals[goal] for goal in objectives), default=0)
            return (row["chunk_id"] not in reserved, row["chunk_id"] not in preferred,
                    rank * (1 + covered) * (1 + units[unit]),
                    not (row.get("article") or row.get("annex")), -len(atoms), position)

        choice = min(remaining, key=priority)
        remaining.remove(choice)
        position, row, rank, objectives, unit, atoms, cost = choice
        if atoms & seen:
            continue
        if tokens + cost > BODY_TOKENS:
            blocked.append(row["chunk_id"])
            continue

        goal = min(objectives, key=lambda value: (goals[value], value), default=None)
        if goal is not None:
            goals[goal] += 1
        units[unit] += 1
        seen.update(atoms)
        tokens += cost
        final.append(row)
        choices.append(dict(chunk_id=row["chunk_id"], ce_rank=position,
                            objective=goal, target_rank=rank, body_tokens=cost))

    if metrics is not None:
        metrics.update(mode="coverage", body_tokens=tokens, token_blocked_ids=blocked, choices=choices,
                       stop_reason="count" if len(final) == min(top_k, FINAL_K) else "end")
    return final, tokens


def _ranking_rows(entries, mode):
    return [dict(entry.chunk, **{k: v for k, v in vars(entry).items() if k != "chunk"},
                 retrieval_method=mode, rank=rank, merged_rank=rank,
                 retrieval_score=entry.reranker_score if mode == "hybrid_rerank" else entry.rrf_score)
            for rank, entry in enumerate(entries, 1)]


def _index_lanes(engine, requests, selected, *, include_structural=True):
    vectors = {}
    fused = {}
    index_pairs = [("atomic", engine._dense, engine._bm25)]
    if include_structural:
        index_pairs.append(("structural", engine._structural_dense, engine._structural_bm25))
    lanes = []
    index_trace = {}
    with ThreadPoolExecutor(max_workers=len(index_pairs)) as workers:
        for objective, request in requests.items():
            dense, sparse = request["dense_query"], request["sparse_query"]
            if dense not in vectors:
                vectors[dense], = engine._dense.embedder.encode([dense])

            def retrieve_index(pair):
                name, dense_index, bm25 = pair
                dense_hits = dense_index.search_vector(vectors[dense], CANDIDATE_K, selected)
                bm25_hits = bm25.search(sparse, CANDIDATE_K, selected)
                return name, fuse(dense_hits, bm25_hits, engine.config.rrf_k)

            key = (dense, sparse)
            if key not in fused:
                fused[key] = list(workers.map(retrieve_index, index_pairs))
            per_index = []
            for name, entries in fused[key]:
                index_trace.setdefault(objective, {})[name] = [
                    dict(chunk_id=entry.chunk["chunk_id"],
                         **{k: v for k, v in vars(entry).items() if k != "chunk"})
                    for entry in entries]
                per_index.append([(name, objective, entry) for entry in entries])
            lanes.append(list(interleave(per_index)))
    return lanes, index_trace


def search(engine, question, targets, selected, top_k, *, rerank=True, global_lane=True,
           include_structural=True):
    requests = {"global": {"dense_query": question, "sparse_query": question}} if global_lane else {}
    requests.update(targets)
    lanes, index_trace = _index_lanes(engine, requests, selected, include_structural=include_structural)
    pool = _candidate_pool(lanes)
    candidate = _ranking_rows(pool, "hybrid")
    rankings = {}
    per_target = {}
    if rerank:
        mode = engine.config.structural.ce_query_mode
        objectives = (targets if targets and mode == "target_query" else
                      {"global": {"rerank_query": question}})
        evaluated = {}
        for objective, request in objectives.items():
            query = ce_query(request["rerank_query"], question, mode)
            if query not in evaluated:
                evaluated[query] = engine._reranker.rerank(query, [replace(entry) for entry in pool])
            rankings[objective] = evaluated[query]
            per_target[objective] = {"query": query, "ranking": [
                {"chunk_id": entry.chunk["chunk_id"], "rank": rank, "score": entry.reranker_score}
                for rank, entry in enumerate(rankings[objective], 1)]}
        unique = {}
        for entry in interleave(rankings.values()):
            unique.setdefault(entry.chunk["chunk_id"], entry)
        ranking = _ranking_rows(unique.values(), "hybrid_rerank")
        for row in ranking:
            cid = row["chunk_id"]
            row["retrieval_sources"] = [
                {"subquery_id": objective, "kind": "retrieval", "rank": hit["rank"],
                 "ce_score": hit["score"]}
                for objective, trace in per_target.items() for hit in trace["ranking"]
                if hit["chunk_id"] == cid]
        final, tokens = select_evidence(ranking, tokenizer_at(engine.config.embedding.path), top_k)
    else:
        ranking = candidate
        final, tokens = ranking[:top_k], None
    return final, dict(candidate=candidate, ranking=ranking, index_rankings=index_trace,
                       target_requests=targets, channel_queries={
                           objective: {field: request[field] for field in ("dense_query", "sparse_query")}
                           for objective, request in requests.items()},
                       ce_scope="global" if "global" in per_target else "target" if rerank else None,
                       target_rankings=per_target, body_tokens=tokens)
