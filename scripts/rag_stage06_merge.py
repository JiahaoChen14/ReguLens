"""Compare merge policies on exactly the same pre-ranked incoming target lists."""

from collections import defaultdict
from itertools import zip_longest

from rag_stage06 import CFG, OUT, K, h, ids, write_row
from rag_stage06_report import rows
from regulens.retrieval_data import Corpus
from regulens.retrieval_experiments import fuse_lists, reserve_targets


def main():
    chunks = {c["chunk_id"]: c for c in Corpus.active().chunks()}
    targets = defaultdict(list)
    for call in rows("ranking"):
        if call["strategy"] == "ce_target_query":
            targets[call["question_id"], call["language"]].append(call)
    global_scores = {
        (r["question_id"], r["language"]): r["queries"][0]["ranking"]
        for r in rows("controls")
        if r["strategy"] == "shared_pool_global_query"
    }
    with (OUT / "merge.jsonl").open("x", encoding="utf8") as stream:
        for c in rows("baseline"):
            key = c["question_id"], c["language"]
            batches = []
            lanes = defaultdict(list)
            for call in targets[key]:
                hits = [dict(chunks[cid], rank=i) for i, cid in enumerate(call["final"], 1)]
                batches.append(dict(round=call["round"], subquery_id=call["subquery_id"], hits=hits))
                lanes[call["subquery_id"]].insert(0, call["final"])
            orders = [
                list(dict.fromkeys(cid for group in zip_longest(*rounds) for cid in group if cid))
                for rounds in lanes.values()
            ]
            union = list(dict.fromkeys(cid for lane in orders for cid in lane))
            allowed = set(union)
            methods = {
                "fixed_rr_cap": ids(h.round_robin(batches, [], article_cap=CFG["article_cap"], top_k=K)),
                "fixed_rr_nocap": ids(h.round_robin(batches, [], article_cap=None, top_k=K)),
                "fixed_reserve": reserve_targets(orders, K, CFG["target_seats"]),
                "fixed_global_ce": [cid for cid in global_scores[key] if cid in allowed],
                "fixed_target_rrf": fuse_lists(orders, [1] * len(orders)),
            }
            sources = {
                cid: [
                    {"objective": b["subquery_id"], "round": b["round"], "rank": row["rank"]}
                    for b in batches
                    for row in b["hits"]
                    if row["chunk_id"] == cid
                ]
                for cid in union
            }
            for method, seq in methods.items():
                if method not in CFG["variants"]["merge"]:
                    continue
                assert set(seq) <= allowed
                write_row(stream, c, method, union, seq, premerge=orders, sources=sources)


if __name__ == "__main__":
    main()
