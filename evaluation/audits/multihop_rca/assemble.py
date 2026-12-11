"""Join original run records and optional audit observations by question and language."""
from collections import Counter
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
from regulens.agent_retrieval import SnapshotEvidence, round_robin
from regulens.retrieval_data import Corpus, contextual_text

HERE = Path(__file__).parent
MEASURED = ROOT / "evaluation/runs/retriever_round1/measured"
HISTORY = ROOT / "data/retrieval/stage_05_stage04_full.json"
GOLD = ROOT / "data/evaluation/external/eu_ai_act_qa_bilingual/gold_mapping.json"
GOALS = {
    "m01": ["医疗例外及禁令", "对被暴露患者的告知"],
    "m03": ["训练算力与系统性风险推定", "系统性风险对开源文档豁免的限制"],
    "m05": ["执法实时远程生物识别限制", "附件 III 高风险分类"],
    "m06": ["招聘筛选类别", "附件 III 与高风险之间的规则", "违反第 16 条的罚款"],
    "m11": ["直接与人交互的告知", "违反透明义务的处罚"],
    "m12": ["适用日期与例外", "禁止行为罚款", "禁令引句及日期例外涉及的两款"],
    "m13": ["第三国提供者的适用范围", "给主管机关的技术文档", "给下游整合者的文档"],
    "a04": ["禁止的行为和对象", "该禁令的特别适用日期"],
    "a11": ["附件 III 高风险规则适用日期", "小型中型资本企业的简化文档"],
    "x71": ["禁止生成的材料", "该禁令的特别适用日期"],
    "x74": ["训练算力与系统性风险推定", "通知义务及期限"],
    "x76": ["招聘筛选的高风险分类", "雇主告知工人及代表"],
    "x77": ["技术与下游文档豁免", "授权代表豁免"],
}

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def index(rows):
    return {c["chunk_id"]: i for i, c in enumerate(rows, 1)}

def coverage(groups, ids):
    ids = set(ids)
    return [ref for ref, group in groups.items() if set(group) <= ids]

def compose(groups, ids):
    hits = coverage(groups, ids)
    return {"complete_groups": hits, "full": len(hits) == len(groups)}

def select(c, k=20):
    return next(r for r in c["runs"] if r["candidate_k"] == k and r["input"] in {"original_en", "expanded_zh"})

def main():
    corpus = Corpus.active()
    chunks = {c["chunk_id"]: c for c in corpus.chunks()}
    store = SnapshotEvidence(corpus.path)
    refs = list(store._rows("legal_references"))
    cases = [c for c in read(MEASURED / "cases.json") if c["query_type"] == "multi_hop"]
    history = {(r["question_id"], r["language"], s): r for s, rows in read(HISTORY)["runs"].items() for r in rows}
    mapping = {c["question_id"]: c for c in read(GOLD)["cases"]}
    lex = {(r["id"], r["language"]): r["bm25"] for r in read(HERE / "bm25_full.json")}
    integrity = read(HERE / "integrity.json")
    dense_path = HERE / "dense_exact.json"
    dense = {(r["id"], r["language"]): r for r in read(dense_path)} if dense_path.exists() else {}
    focus_path = HERE / "focused_en.json"
    focused = read(focus_path) if focus_path.exists() else {}
    control_path = HERE / "rerank_query_control.json"
    controls = {(r["id"], r["language"]): r["calls"] for r in read(control_path)} if control_path.exists() else {}
    out, stats = [], Counter()
    for c in cases:
        qid, lang = c["question_id"], c["language"]
        groups = c["gold_groups"]
        golds = set().union(*map(set, groups.values()))
        mapped = mapping[qid]
        assert {r["gold_ref"]: {v["chunk_id"] for v in r["chunks"]} for r in mapped["references"]} == {
            ref: set(ids) for ref, ids in groups.items()}
        for r in mapped["references"]:
            for mapped_chunk in r["chunks"]:
                chunk = chunks[mapped_chunk["chunk_id"]]
                assert all(chunk[k] == mapped_chunk[k] for k in ("celex", "structure_path") if k in mapped_chunk)
                quote = (r.get("locally_reviewed_evidence") or {}).get("quote")
                if quote:
                    assert quote.casefold() in " ".join(chunk["text"].split()).casefold()
        runs = []
        for r in c["runs"]:
            modes = {}
            for name, mode in r["modes"].items():
                ranking = mode["candidates"]
                for k, score in mode["scores"].items():
                    assert compose(groups, list(index(ranking[:int(k)])))["full"] == bool(score["full_recall"])
                modes[name] = {"final": compose(groups, index(ranking[:10])),
                               "pool": compose(groups, index(ranking)),
                               "gold": {p["chunk_id"]: p for p in ranking if p["chunk_id"] in golds},
                               "top30": ranking[:30]}
            runs.append({"width": r["candidate_k"], "input": r["input"], "modes": modes})
        standard = next(r["modes"] for r in runs if r["width"] == 20 and r["input"] in {"original_en", "expanded_zh"})
        r1, r2, r3, r4 = (standard[k] for k in ("dense", "bm25", "hybrid", "hybrid_rerank"))
        label = ("full" if r4["final"]["full"] else "pool_gap" if not r4["pool"]["full"]
                 else "reranker_loss" if r3["final"]["full"] else "both_rankings_outside_top10")
        for l in (lang, "all", c["cohort"]):
            for name, passed in [("n", True), (label, True), ("Dense_pool_fail", not r1["pool"]["full"]),
                                 ("BM25_pool_fail", not r2["pool"]["full"]),
                                 ("RRF_full", r3["final"]["full"]), ("R4_full", r4["final"]["full"]),
                                 ("RRF_rescue", r3["final"]["full"] and not r1["final"]["full"]),
                                 ("RRF_loss_vs_Dense", r1["final"]["full"] and not r3["final"]["full"]),
                                 ("CE_rescue", r4["final"]["full"] and not r3["final"]["full"])]:
                stats[f"{l}/{name}"] += int(passed)
        replay = c["replay"]
        merges = {key: compose(groups, v["chunk_ids"]) | {"ids": v["chunk_ids"]} for key, v in replay["merges"].items()}
        calls = [{"id": x["subquery_id"], "round": x["round"], "queries": x["queries"],
                  "stage_gold": {k: v["gold"] for k, v in x["channels"].items()},
                  "pool_gold": x["reranked"]["candidate_gold"], "top10_gold": x["reranked"]["final_gold"],
                  "historical_final_gold": x["historical_final_gold"],
                  "draft_goal": x.get("assigned_draft_objective_gold")} for x in replay["calls"]]
        controlled = {(x["id"], x["round"]): x for x in controls.get((qid, lang), [])}
        control_out = {}
        for variant in ("baseline_top10", "focused_only_top10"):
            control_batches = []
            for call in replay["calls"]:
                key = (call["subquery_id"], call["round"])
                original = [r["chunk_id"] for r in call["reranked"]["candidates"][:10]]
                ids = controlled[key][variant] if key in controlled else original
                control_batches.append({"subquery_id": key[0], "round": key[1], "hits": [
                    {**chunks[cid], "rank": i} for i, cid in enumerate(ids, 1)]})
            control_out[variant] = {
                "union": compose(groups, {p["chunk_id"] for b in control_batches for p in b["hits"]}),
                "merged": compose(groups, index(round_robin(control_batches, [], article_cap=3, top_k=10))),
            }
        if controlled:
            assert control_out["baseline_top10"]["merged"]["full"] == merges["production"]["full"]
        agents = {}
        for s in "ABCDE":
            h = history[qid, lang, s]
            hits = index(h["hits"])
            assert compose(groups, hits)["full"] == bool(h["quality"]["full_recall@10"])
            batches = h["retrieved"]
            union = {cid for b in batches for cid in index(b["hits"])}
            first = [{**b, "hits": [{**chunks[p["chunk_id"]], "rank": i} for i, p in enumerate(b["hits"], 1)]}
                     for b in batches if b["round"] == 1]
            first_merge = round_robin(first, [], article_cap=3 if s != "A" else None, top_k=10)
            agents[s] = {"plans": h["sub_queries"], "coverage": h["coverage"], "status": h["status"],
                         "retriever_calls": h["retriever_calls"], "rewrites": h["rewrites"],
                         "history_retrieved_gold": [{"id": b["subquery_id"], "round": b["round"],
                             "queries": b["queries"], "gold_ranks": {cid: i for cid, i in index(b["hits"]).items() if cid in golds}}
                             for b in batches], "first_merge": compose(groups, index(first_merge)),
                         "final": compose(groups, hits), "merged_gold_ranks": {cid: i for cid, i in hits.items() if cid in golds},
                         "cross_edges": h["cross_references"], "cross_gold": [x for x in h["cross_references"]
                             if x["target_chunk_id"] in golds], "retrieved_union": compose(groups, union)}
            stats[f"{s}/{lang}/full"] += agents[s]["final"]["full"]
        seeds = r4["top30"][:10]
        missing = golds - index(seeds).keys()
        direct = []
        for p in seeds:
            source = chunks[p["chunk_id"]]
            for seg in source["source_segment_ids"]:
                for ref in store.references[seg]:
                    found = [t["chunk_id"] for t in store.targets[ref["target_node_id"]] if t["chunk_id"] in missing]
                    if found:
                        direct.append({"seed_rank": p["rank"], "source": source["structure_path"],
                                       "reference": ref["reference_text"], "target": ref["target_structure_path"],
                                       "missing_gold_hits": found})
        probe_edges = store.expand([chunks[p["chunk_id"]] for p in seeds], "q", [],
                                   max_chunks=6, max_depth=2, per_reference=2)
        probe_gold = [e["chunk"]["chunk_id"] for e in probe_edges if e["chunk"]["chunk_id"] in missing]
        expanded = compose(groups, set(index(seeds)) | set(probe_gold))
        stats["graph/direct_tracks"] += bool(direct)
        stats["graph/synthetic_added_tracks"] += bool(probe_gold)
        stats["graph/synthetic_full_rescue"] += bool(missing) and expanded["full"]
        focused_calls = focused.get(qid, [])
        focused_runs = [r | compose(groups, (p["id"] for p in r["ranking"][:10])) for r in focused_calls]
        focused_union = compose(groups, {p["id"] for r in focused_calls for p in r["ranking"][:10]}) if focused_calls else None
        manual_batches = [{"subquery_id": str(i), "round": 1, "hits": [
            {**chunks[p["id"]], "rank": rank} for rank, p in enumerate(r["ranking"][:10], 1)]}
            for i, r in enumerate(focused_calls, 1)]
        focused_merge = compose(groups, index(round_robin(manual_batches, [], article_cap=3, top_k=10))) if manual_batches else None
        exact = dense.get((qid, lang))
        exact_gold, exact_top100 = None, None
        if exact:
            exact_gold = {cid: {"rank": i, "cosine": s} for i, (cid, s) in enumerate(exact["ranking"], 1) if cid in golds}
            exact_top100 = exact["ranking"][:100]
        out.append({"id": qid, "language": lang, "question": c["question"], "cohort": c["cohort"],
                    "objectives": dict(zip(groups, GOALS[qid], strict=True)),
                    "gold_groups": groups, "gold_status": integrity, "gold_chunks": {
                        cid: chunks[cid] | {"actual_model_input": contextual_text(chunks[cid])} for cid in sorted(golds)},
                    "main_diagnosis": label, "original_runs": runs, "exact_dense_gold": exact_gold,
                    "exact_dense_top100": exact_top100, "bm25_full": lex[qid, lang],
                    "focused_english_calls": focused_runs, "focused_english_union": focused_union, "focused_english_merge": focused_merge,
                    "replay_d": {"calls": calls, "merges": merges, "rerank_query_control": control_out if controlled else None}, "historical_agents": agents,
                    "graph_probe": {"direct_opportunities": direct, "added_gold": probe_gold, "union": expanded}})
    stats["gold/track_unique_chunks"] = len({cid for c in out for cid in c["gold_chunks"]})
    stats["gold/refs_total_snapshot"] = len(refs)
    for r in refs:
        stats[f"graph_refs/{r['reference_type']}/{r['resolution_status']}"] += 1
    for key in ("union", "uncapped", "production"):
        stats["replay/" + key] = sum(c["replay_d"]["merges"][key]["full"] for c in out)
    target = HERE / "diagnosis.json"
    target.write_text(json.dumps({"counts": dict(sorted(stats.items())), "tracks": out}, ensure_ascii=False, indent=2), encoding="utf-8")

if __name__ == "__main__":
    main()



