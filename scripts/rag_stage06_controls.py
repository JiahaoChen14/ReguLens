"""Score multi-query and cross-language controls on frozen Stage 06 candidate lists."""

from collections import defaultdict
import json
from time import perf_counter

from rag_stage06 import CFG, K, OUT, h, ids, write_row
from regulens.retrieval import Retriever
from regulens.rrf import Candidate


def main():
    cases = [json.loads(l) for l in (OUT / "baseline.jsonl").read_text(encoding="utf8").splitlines()]
    runs = {
        (r["question_id"], r["language"], r["strategy"]): r
        for l in (OUT / "retrieval.jsonl").read_text(encoding="utf8").splitlines()
        if (r := json.loads(l))
    }
    replay = defaultdict(list)
    for line in (OUT / "ranking.jsonl").read_text(encoding="utf8").splitlines():
        r = json.loads(line)
        if r["strategy"] == "ce_target_query":
            replay[r["question_id"], r["language"]].append(r)
    with Retriever() as retr, (OUT / "controls.jsonl").open("x", encoding="utf8") as f:
        chunks = {c["chunk_id"]: c for c in retr.corpus.chunks()}

        def rank(query, seq):
            candidates = [Candidate(chunks[cid], rrf_rank=i) for i, cid in enumerate(seq, 1)]
            start = perf_counter()
            result = retr._reranker.rerank(query, candidates)
            return [r.chunk["chunk_id"] for r in result], (perf_counter() - start) * 1000

        for c in cases:
            qid, lang = c["question_id"], c["language"]
            question = c["args"]["query"]
            for name in ["stem_hybrid", "raw_hybrid", "paired_en_hybrid"] + (
                ["three_lane"] if lang == "zh" else []
            ):
                if (qid, lang, name) not in runs:
                    continue
                seq = runs[qid, lang, name]["ranking"]
                after, ms = rank(question, seq)
                write_row(f, c, name + "_ce", seq, after, query=question, latency_ms=ms)
            for name in CFG["variants"]["bundles"]:
                if (qid, lang, name) not in runs:
                    continue
                run = runs[qid, lang, name]
                batches = []
                traces = []
                for i, q in enumerate(run["bundle"]["queries"]):
                    after, ms = rank(q["query"], q["hybrid"])
                    batches.append(
                        dict(
                            subquery_id=str(i),
                            round=1,
                            hits=[dict(chunks[cid], rank=j) for j, cid in enumerate(after[:K], 1)],
                        )
                    )
                    traces.append(dict(query=q["query"], pool=q["hybrid"], ranking=after, latency_ms=ms))
                final = ids(h.round_robin(batches, [], article_cap=CFG["article_cap"], top_k=K))
                write_row(
                    f,
                    c,
                    name + "_target_ce",
                    run["pool"],
                    final,
                    queries=traces,
                    premerge=[ids(b["hits"]) for b in batches],
                )
            calls = replay[qid, lang]
            # One shared union and stable tie order for every scorer on this track.
            union = list(dict.fromkeys(cid for r in calls for cid in r["pool"]))
            for mode in CFG["ce_modes"]:
                from regulens.reranker import ce_query

                batches, traces = [], []
                for r in calls:
                    query = ce_query(r["query"], question, mode)
                    order, ms = rank(query, union)
                    batches.append(
                        dict(
                            subquery_id=r["subquery_id"],
                            round=r["round"],
                            hits=[dict(chunks[cid], rank=j) for j, cid in enumerate(order[:K], 1)],
                        )
                    )
                    traces.append(dict(query=query, ranking=order, latency_ms=ms))
                seq = ids(h.round_robin(batches, [], article_cap=CFG["article_cap"], top_k=K))
                write_row(
                    f,
                    c,
                    "shared_pool_" + mode,
                    union,
                    seq,
                    queries=traces,
                    premerge=[ids(b["hits"]) for b in batches],
                )
            f.flush()


if __name__ == "__main__":
    main()
