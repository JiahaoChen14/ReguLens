"""Controlled Stage 06 experiments. Run after the baseline gate."""

import argparse
import os
from collections import defaultdict
import json
from pathlib import Path
import sys
from time import perf_counter
import tomllib

import retriever_ablation as h
from rag_stage06_baseline import FIRST, OUT
from regulens.bm25 import BM25Index
from regulens.reranker import ce_query
from regulens.retrieval import Retriever
from regulens.retrieval_data import write_json
from regulens.retrieval_experiments import (
    channel_reservation,
    english_tokens,
    fuse_lists,
    lexical_data,
    query_bundle,
    reserve_targets,
)
from regulens.rrf import Candidate

CFG = tomllib.loads(
    Path(os.environ.get("REGULENS_STAGE06_CONFIG", h.ROOT / "evaluation/rag_stage06.toml")).read_text(
        encoding="utf8"
    )
)
K = CFG["final_k"]


def ids(rows):
    return [r["chunk_id"] for r in rows]


def score(pool, ranking, groups):
    gold = {cid for group in groups.values() for cid in group}
    found = gold.intersection(pool)
    final = ranking[:K]
    from evaluation.metrics import ranking as metrics

    return {key: val["value"] for key, val in metrics(final, dict.fromkeys(gold, 1), K).items()} | {
        "candidate_recall": len(found) / len(gold),
        "candidate_full": int(found == gold),
        "chunk_recall": len(gold.intersection(final)) / len(gold),
        "precision": len(gold.intersection(final)) / K,
        "final_full": int(all(set(g) <= set(final) for g in groups.values())),
        "gold_ranks": {cid: ranking.index(cid) + 1 if cid in ranking else None for cid in sorted(gold)},
    }


def write_row(f, case, name, pool, ranking, **extras):
    row = {k: case[k] for k in ("question_id", "language", "cohort", "gold_groups")}
    row.update(
        strategy=name,
        pool=pool,
        ranking=ranking,
        final=ranking[:K],
        metrics=score(pool, ranking, case["gold_groups"]),
        **extras,
    )
    f.write(json.dumps(row, ensure_ascii=False) + "\n")


def develop(cases):
    totals = defaultdict(list)
    used = []
    for c in cases:
        if c["query_type"] != "single_hop" or c["cohort"] != "disjoint_gold":
            continue
        label = "original_en" if c["language"] == "en" else "expanded_zh"
        (run,) = [r for r in c["runs"] if r["input"] == label and r["candidate_k"] == CFG["candidate_k"]]
        channels = [ids(run["modes"][m]["candidates"]) for m in ("dense", "bm25")]
        used.append([c["question_id"], c["language"]])
        for w in CFG["weight_grid"]:
            ranks = fuse_lists(channels, [w, 1])
            totals[w].append(score(ranks, ranks, c["gold_groups"])["ndcg"])
    means = {w: sum(v) / len(v) for w, v in totals.items()}
    best = max(means, key=lambda w: (means[w], -abs(w - 1)))
    return dict(dense_weight=best, bm25_weight=1, development=used, mean_ndcg=means)


def retrieval(f, retr, cases, queries, output):
    dev = None
    if "weighted" in CFG["variants"]["fusion"]:
        dev = develop(cases)
        write_json(output / "weights.json", dev)
    stem = None
    if "stem" in CFG["variants"]["lexical"]:
        start = perf_counter()
        data = lexical_data(retr.corpus.chunks(), english_tokens)
        stem = BM25Index(data, english_tokens)
        write_json(output / "bm25_snowball.json", data)
        write_json(
            output / "stem_build.json", {"seconds": perf_counter() - start, "corpus": retr.corpus.identity}
        )
    retr._dense.search("EU AI Act", 20, {})
    for c in cases:
        if c["query_type"] != "multi_hop":
            continue
        q = queries[c["question_id"]]
        lang = c["language"]
        question = q[lang]
        sparse = q["glossary"] if lang == "zh" else question
        for depth in CFG["depths"]:
            started = perf_counter()
            dense = ids([r for r, _ in retr._dense.search(question, depth, {})])
            dt = (perf_counter() - started) * 1000
            started = perf_counter()
            bm = ids([r for r, _ in retr._bm25.search(sparse, depth, {})])
            bt = (perf_counter() - started) * 1000
            channels = [dense, bm]
            start = perf_counter()
            ranks = fuse_lists(channels, [1, 1])
            ft = (perf_counter() - start) * 1000
            for mode, seq, ms in [("dense", dense, dt), ("bm25", bm, bt), ("hybrid", ranks, dt + bt + ft)]:
                write_row(
                    f,
                    c,
                    f"{mode}_k{depth}",
                    seq,
                    seq,
                    queries=(
                        [question] if mode == "dense" else [sparse] if mode == "bm25" else [question, sparse]
                    ),
                    latency_ms=ms,
                    channel_calls=2 if mode == "hybrid" else 1,
                )
            if depth != CFG["candidate_k"]:
                continue
            if dev:
                seq = fuse_lists(channels, [dev["dense_weight"], 1])
                write_row(f, c, "weighted", ranks, seq, channels=channels)
            if "reserved_channels" in CFG["variants"]["fusion"]:
                seq = channel_reservation(channels, CFG["channel_seats"])
                write_row(f, c, "reserved_channels", ranks, seq, channels=channels)
            for name, index, text in [
                ("stem", stem, sparse),
                ("raw", retr._bm25, question),
                ("paired_en", retr._bm25, q["en"]),
            ]:
                if name not in CFG["variants"]["lexical"]:
                    continue
                started = perf_counter()
                lexical = ids([r for r, _ in index.search(text, depth, {})])
                seq = fuse_lists([dense, lexical], [1, 1])
                write_row(
                    f,
                    c,
                    name + "_bm25",
                    lexical,
                    lexical,
                    sparse_query=text,
                    latency_ms=(perf_counter() - started) * 1000,
                )
                write_row(f, c, name + "_hybrid", seq, seq, dense=dense, bm25=lexical, sparse_query=text)
            if lang == "zh" and CFG["variants"]["three_lane"]:
                lanes = [dense] + [
                    ids([r for r, _ in retr._bm25.search(q[t], depth, {})]) for t in ("en", "zh")
                ]
                seq = fuse_lists(lanes, [1] * 3)
                write_row(f, c, "three_lane", seq, seq, channels=lanes, channel_calls=3)
        bundles = [
            ("oracle", q["oracle"], CFG["candidate_k"]),
            ("budget_single", [], CFG["candidate_k"] * len(q["oracle"])),
        ]
        if "human_rewrite" in q:
            bundles.append(("human_rewrite", [q["human_rewrite"][lang]], CFG["candidate_k"]))
        if "blind_targets" in q:
            blind = q["blind_targets"][lang]
            if not blind:
                raise ValueError("Missing blind targets")
            bundles.extend(
                [
                    ("blind", blind, CFG["candidate_k"]),
                    ("blind_budget_single", [], len(blind) * CFG["candidate_k"]),
                ]
            )
        for label, targets, depth in bundles:
            if label not in CFG["variants"]["bundles"]:
                continue
            bundle = query_bundle(retr._dense, retr._bm25, question, targets, depth, CFG["rrf_k"])
            seq = fuse_lists([run["hybrid"] for run in bundle["queries"]], [1] * len(bundle["queries"]))
            write_row(
                f,
                c,
                label,
                bundle["union"],
                seq,
                bundle=bundle,
                depth=depth,
                channel_calls=2 * len(bundle["queries"]),
                latency_ms=sum(r["milliseconds"] for r in bundle["queries"]),
            )
        f.flush()


def ranking(f, retr, cases):
    chunks = {c["chunk_id"]: c for c in retr.corpus.chunks()}
    for c in cases:
        if c["query_type"] != "multi_hop":
            continue
        original = c["question"]
        streams = defaultdict(list)
        for call in c["replay"]["calls"]:
            old = call["queries"]["rerank_query"]
            target = old.removesuffix("\n" + original)
            pool = sorted(call["reranked"]["candidates"], key=lambda r: r["rrf_rank"])
            for mode in CFG["ce_modes"]:
                query = ce_query(target, original, mode)
                batch = [Candidate(chunks[r["chunk_id"]], rrf_rank=r["rrf_rank"]) for r in pool]
                started = perf_counter()
                ranked = retr._reranker.rerank(query, batch)
                scores = {r.chunk["chunk_id"]: r.reranker_score for r in ranked}
                streams[mode].append(
                    dict(
                        subquery_id=call["subquery_id"],
                        round=call["round"],
                        hits=[dict(chunks[cid], rank=i) for i, cid in enumerate(list(scores)[:K], 1)],
                    )
                )
                write_row(
                    f,
                    c,
                    "ce_" + mode,
                    ids(pool),
                    list(scores),
                    scores=scores,
                    query=query,
                    subquery_id=call["subquery_id"],
                    round=call["round"],
                    latency_ms=(perf_counter() - started) * 1000,
                )
        batches = streams["target_query"]
        # Replay applies newest round first; reservation and fusion use one stream per objective.
        orders = []
        for target_id in dict.fromkeys(b["subquery_id"] for b in batches):
            part = [b for b in batches if b["subquery_id"] == target_id]
            orders.append(ids(h.round_robin(part, [], article_cap=None, top_k=K)))
        union = list(dict.fromkeys(cid for order in orders for cid in order))
        all_pool = list(
            dict.fromkeys(cid for call in c["replay"]["calls"] for cid in ids(call["reranked"]["candidates"]))
        )
        for name, cap in [("rr_cap", CFG["article_cap"]), ("rr_nocap", None)]:
            seq = ids(h.round_robin(batches, [], article_cap=cap, top_k=K))
            write_row(f, c, name, all_pool, seq, premerge=[ids(b["hits"]) for b in batches])
        write_row(
            f,
            c,
            "target_reservation",
            all_pool,
            reserve_targets(orders, K, CFG["target_seats"]),
            premerge=orders,
        )
        write_row(f, c, "target_rrf_merge", all_pool, fuse_lists(orders, [1] * len(orders)), premerge=orders)
        for name, pool in [("global_ce", all_pool), ("global_merge", union)]:
            batch = [Candidate(chunks[cid], rrf_rank=i) for i, cid in enumerate(pool, 1)]
            seq = [r.chunk["chunk_id"] for r in retr._reranker.rerank(original, batch)]
            write_row(f, c, name, pool, seq, query=original, premerge=orders)
        for mode, bm in streams.items():
            seq = ids(h.round_robin(bm, [], article_cap=CFG["article_cap"], top_k=K))
            write_row(f, c, "merge_" + mode, all_pool, seq, premerge=[ids(b["hits"]) for b in bm])
        f.flush()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["retrieval", "ranking"])
    p.add_argument("--output", type=Path, default=OUT)
    p.add_argument("--stem-library", type=Path, help="Optional directory containing snowballstemmer 2.2.0")
    args = p.parse_args()
    if args.stem_library:
        sys.path.append(str(args.stem_library))
        try:
            import snowballstemmer
        finally:
            sys.path.remove(str(args.stem_library))
    baseline = [
        json.loads(l) for l in (args.output / "baseline.jsonl").read_text(encoding="utf8").splitlines()
    ]
    if len(baseline) != 26 or not all(all(r["matches"].values()) for r in baseline):
        raise ValueError("Historical baseline gate failed")
    cases = h.read_json(FIRST / "cases.json")
    queries = h.read_json(h.ROOT / CFG["queries"])
    with Retriever() as retr, (args.output / (args.phase + ".jsonl")).open("x", encoding="utf8") as stream:
        if args.phase == "ranking":
            ranking(stream, retr, cases)
        else:
            retrieval(stream, retr, cases, queries, args.output)


if __name__ == "__main__":
    main()
