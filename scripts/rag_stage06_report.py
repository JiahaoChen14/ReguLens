"""Summarize raw Stage 06 outputs, preserving cohort and language denominators."""

from collections import defaultdict
from importlib.metadata import version
import json
import platform
from statistics import mean, median
import subprocess
import sys

from rag_stage06 import CFG, FIRST, OUT, h, score
from regulens.knowledge import active_snapshot
from regulens.retrieval_data import hash_file, write_json


def rows(name):
    with (OUT / (name + ".jsonl")).open(encoding="utf8") as stream:
        return [json.loads(l) for l in stream]


def main():
    base = rows("baseline")
    assert len(base) == 26 and all(all(r["matches"].values()) for r in base)
    data = []
    for c in base:
        for mode, run in c["modes"].items():
            ranks = [r["chunk_id"] for r in run["candidates"]]
            data.append(
                {
                    **{k: c[k] for k in ("question_id", "cohort", "language", "gold_groups")},
                    "strategy": "baseline_" + mode,
                    "metrics": score(ranks, ranks, c["gold_groups"]),
                    "latency_ms": run["telemetry"]["total_ms"],
                }
            )
    for file in ("retrieval", "ranking", "structure", "controls", "merge"):
        data.extend(rows(file))
    fixed = h.read_json(h.ROOT / CFG["queries"])
    write_json(OUT / "queries.json", fixed)
    write_json(
        OUT / "questions_only.json",
        {qid: {lang: q[lang] for lang in ("en", "zh")} for qid, q in fixed.items()},
    )
    audit = h.read_json(h.ROOT / "evaluation/audits/multihop_rca/diagnosis.json")
    old_ranks = {(r["id"], r["language"]): r for r in audit["tracks"]}
    with (OUT / "cases.jsonl").open("w", encoding="utf8") as stream:
        for case in base:
            qid, lang = case["question_id"], case["language"]
            key = qid, lang
            ids = {cid for group in case["gold_groups"].values() for cid in group}
            by_stage = {}
            for mode, run in case["modes"].items():
                ranked = [c["chunk_id"] for c in run["candidates"]]
                by_stage[mode] = {
                    cid: ranked.index(cid) + 1 if cid in ranked else None for cid in sorted(ids)
                }
            subset = [r for r in data if (r["question_id"], r["language"]) == key]
            oracle_count = len(fixed[qid]["oracle"])
            item = dict(
                question_id=qid,
                language=lang,
                question=case["args"]["query"],
                cohort=case["cohort"],
                gold_groups=case["gold_groups"],
                fixed_queries=fixed[qid],
                baseline_gold_ranks=by_stage,
                historical_exact_dense_gold=old_ranks[key]["exact_dense_gold"],
                historical_bm25=old_ranks[key]["bm25_full"],
                query_counts={
                    "direct": dict(queries=1, dense_calls=1, bm25_calls=1),
                    "oracle": dict(queries=oracle_count, dense_calls=oracle_count, bm25_calls=oracle_count),
                    "budget_single": dict(queries=1, dense_calls=1, bm25_calls=1),
                    "three_lane": dict(queries=1, dense_calls=1, bm25_calls=2) if lang == "zh" else None,
                    "historical_replay_calls": sum(r["strategy"] == "ce_target_query" for r in subset),
                },
                conditions=[
                    dict(
                        strategy=r["strategy"],
                        metrics=r["metrics"],
                        **{k: r[k] for k in ("subquery_id", "round", "query", "premerge", "final") if k in r}
                    )
                    for r in subset
                ],
            )
            stream.write(json.dumps(item, ensure_ascii=False) + "\n")
    summary = defaultdict(list)
    for r in data:
        if len(r.get("final", [])) > 10 or len(set(r.get("final", []))) != len(r.get("final", [])):
            raise ValueError("Invalid final budget or duplicate chunk")
        summary[r["strategy"], r["cohort"], r["language"]].append(r)
    summaries = []
    metrics = (
        "hit_rate",
        "mrr",
        "ndcg",
        "candidate_recall",
        "candidate_full",
        "chunk_recall",
        "precision",
        "final_full",
    )
    for (strategy, co, lang), records in summary.items():
        times = [r["latency_ms"] for r in records if "latency_ms" in r]
        summaries.append(
            dict(
                strategy=strategy,
                cohort=co,
                language=lang,
                n=len(records),
                unit="subquery" if strategy.startswith("ce_") else "track",
                candidate_complete=sum(r["metrics"]["candidate_full"] for r in records),
                final_complete=sum(r["metrics"]["final_full"] for r in records),
                p50_ms=median(times) if times else None,
                **{m: mean(r["metrics"][m] for r in records) for m in metrics}
            )
        )
    write_json(OUT / "summary.json", summaries)
    gold_fates = []
    for r in data:
        if not r["strategy"].startswith("fixed_") and r["strategy"] not in {
            "rr_cap",
            "rr_nocap",
            "target_reservation",
            "global_merge",
            "global_ce",
            "target_rrf_merge",
            "merge_target_plus_original",
        }:
            continue
        incoming = r["premerge"]
        pool = set(r["pool"])
        for cid in sorted({cid for g in r["gold_groups"].values() for cid in g}):
            before = [lane.index(cid) + 1 if cid in lane else None for lane in incoming]
            final = r["final"]
            reason = (
                "selected"
                if cid in final
                else (
                    "absent_from_scored_pool"
                    if cid not in pool
                    else (
                        "outside_global_top10"
                        if r["strategy"] == "global_ce"
                        else (
                            "outside_incoming_target_lists"
                            if not any(before)
                            else "excluded_by_merge_policy_at_10"
                        )
                    )
                )
            )
            if reason == "excluded_by_merge_policy_at_10" and r["strategy"] == "fixed_rr_cap":
                no_cap = next(
                    t
                    for t in data
                    if t["strategy"] == "fixed_rr_nocap"
                    and (t["question_id"], t["language"]) == (r["question_id"], r["language"])
                )
                if cid in no_cap["final"]:
                    reason = "lost_when_article_cap_enabled"
            gold_fates.append(
                dict(
                    question_id=r["question_id"],
                    language=r["language"],
                    chunk_id=cid,
                    strategy=r["strategy"],
                    premerge_ranks=before,
                    reason=reason,
                    final_rank=final.index(cid) + 1 if cid in final else None,
                )
            )
    write_json(OUT / "merge_gold_fates.json", gold_fates)
    snap = active_snapshot(OUT / "corpus")
    segments = {
        s["segment_id"]: s["text"].strip()
        for l in (snap / "legal_nodes.jsonl").read_text(encoding="utf8").splitlines()
        for s in json.loads(l)["text_segments"]
    }
    counts = [0, 0]
    for l in (snap / "chunks.jsonl").read_text(encoding="utf8").splitlines():
        c = json.loads(l)
        if c["retrievable"]:
            texts = [segments[s] for s in c["source_segment_ids"] if segments[s]]
            counts[0] += int(bool(texts) and c["text"].strip().startswith(texts[0]))
            counts[0] += int(bool(texts) and c["text"].strip().endswith(texts[-1]))
            counts[1] += 2
    write_json(
        OUT / "boundaries.json",
        dict(
            exact_boundary_matches=counts[0],
            tested_boundaries=counts[1],
            definition="starts/ends with the entire first/last nonempty mapped legal segment",
        ),
    )
    files = sorted((h.ROOT / "scripts").glob("rag_stage06*.py")) + [
        h.ROOT / "evaluation/rag_stage06.toml",
        h.ROOT / CFG["queries"],
        h.ROOT / "tests/test_rag_stage06.py",
    ]
    files.extend(sorted((h.ROOT / "src/regulens").glob("*.py")))
    old = h.read_json(FIRST / "manifest.json")
    pinned = [
        FIRST / "manifest.json",
        FIRST / "cases.json",
        h.GOLD_FILE,
        h.QUESTION_FILE,
        h.ROOT / "evaluation/audits/multihop_rca/focused_en.json",
        h.ROOT / "evaluation/retriever_ablation.toml",
        h.ROOT / "config/retrieval.toml",
    ]
    manifest = dict(
        commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=h.ROOT, text=True).strip(),
        python=sys.version,
        platform=platform.platform(),
        packages={p: version(p) for p in ("torch", "qdrant-client", "transformers")},
        historical_retrieval=old["retrieval"],
        dense_manifest=old["dense_manifest"],
        historical_input_sha256=old["input_sha256"],
        fixed_gold_sha256=hash_file(h.GOLD_FILE),
        experimental_snapshot=snap.name,
        config=CFG,
        source_sha256={p.relative_to(h.ROOT).as_posix(): hash_file(p) for p in files + pinned},
        baseline_order_comparisons=sum(len(c["matches"]) for c in base),
        output_sha256={
            p.relative_to(OUT).as_posix(): hash_file(p)
            for p in OUT.rglob("*")
            if p.is_file() and p.name not in {"manifest.json", "report.md"}
        },
    )
    write_json(OUT / "manifest.json", manifest)


if __name__ == "__main__":
    main()
