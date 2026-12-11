"""Run isolated Retriever ablations without rebuilding indexes or invoking the Agent."""
import argparse
import csv
from collections import Counter, defaultdict
from dataclasses import asdict, replace
from datetime import datetime, timezone
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import re
from statistics import mean
import sys
from time import perf_counter
import tomllib

from evaluate_external_benchmark import BILINGUAL, FIXTURES, HIT_FIELDS, ROOT, freeze, percentiles, read_json
from evaluate_stage04 import quality as historical_quality

sys.path.insert(0, str(ROOT))

from evaluation.dataset import load_dataset
from evaluation.metrics import unit
from evaluation.settings import object_digest, provenance
from regulens.agent import AgentConfig
from regulens.agent_retrieval import explicit_locations, round_robin
from regulens.bm25 import index_path, tokenize
from regulens.retrieval import Retriever
from regulens.retrieval_config import load_retrieval_config, positive
from regulens.retrieval_data import Corpus, hash_file, write_json


QUESTION_FILE = BILINGUAL / "questions.json"
GOLD_FILE = BILINGUAL / "gold_mapping.json"


def now():
    return datetime.now(timezone.utc).isoformat()


def cohort(cfg, corpus, chunks):
    gold = read_json(GOLD_FILE)
    if gold["corpus"] != corpus.identity:
        raise ValueError("Stage 03.2 Gold and the active snapshot differ")
    mappings = {row["question_id"]: row for row in gold["cases"]}
    _, cases = load_dataset(ROOT / cfg["agent_quality"], corpus, chunks)
    locked = [case for case in cases if case.split == "test"]
    excluded = set(read_json(ROOT / cfg["holdout"])["case_ids"]) | {case.upstream_question_id for case in locked}
    exposed = {cid for qid in excluded for cid in mappings[qid]["gold_chunk_ids"]}
    exposed.update(cid for case in locked for cid in case.expected_chunk_ids)
    selected = []
    for question in read_json(QUESTION_FILE):
        qid = question["question_id"]
        mapping = mappings[qid]
        if qid in excluded or mapping["status"] != "mapped":
            continue
        selected.append({**question, "mapping": mapping,
                         "cohort": "shared_locked_gold" if exposed.intersection(mapping["gold_chunk_ids"])
                         else "disjoint_gold"})
    return selected, excluded, {case.question_id: case for case in cases if case.split == "dev"}


def expand_queries(cfg, selected, output):
    started = perf_counter()
    terms = cfg["expansion"]
    record = {"started_at_utc": now(), "rules_sha256": object_digest(terms),
              "method": "literal_glossary_and_explicit_legal_locations", "queries": {}}
    for question in selected:
        qid, text = question["question_id"], question["query_zh"]
        coordinates = []
        for loc in explicit_locations(text):
            if loc["kind"] == "paragraph" and loc["article"]:
                coordinates.append(f"Article {loc['article']}({loc['number']})")
            else:
                coordinates.append(f"{loc['kind'].title()} {loc['number']}")
        matched = {key: value for key, value in terms.items() if key in text}
        english = [*coordinates, *matched.values(), *re.findall(r"[A-Za-z][A-Za-z0-9-]+", text)]
        query = " ".join(dict.fromkeys(english))
        record["queries"][qid] = {"input_sha256": sha256(text.encode()).hexdigest(), "query": query or text,
                                  "matched_rules": matched, "coordinates": coordinates, "fallback_raw": not query}
    record.update(complete=True, finished_at_utc=now(), elapsed_seconds=perf_counter() - started)
    write_json(output, record)


class ObservedRetriever(Retriever):
    """Observe the production ranker before retrieve() truncates its output."""

    def _rank(self, mode, dense_query, sparse_query, rerank_query, selected, limit, stats):
        candidates = super()._rank(mode, dense_query, sparse_query, rerank_query, selected, limit, stats)
        self.candidates = [
            {key: (entry.chunk if key in entry.chunk else vars(entry)).get(key)
             for key in HIT_FIELDS if key not in {"rank", "retrieval_score"}} | {"rank": rank}
            for rank, entry in enumerate(candidates, 1)
        ]
        return candidates


def gold_groups(question):
    return {ref["gold_ref"]: {row["chunk_id"] for row in ref["chunks"]}
            for ref in question["mapping"]["references"]}


def evidence(rows, groups):
    ranks = {row["chunk_id"]: i for i, row in enumerate(rows, 1)}
    return {ref: {"complete": ids <= ranks.keys(),
                  "chunk_ranks": {cid: ranks.get(cid) for cid in sorted(ids)}}
            for ref, ids in groups.items()}


def score(rows, groups, chunks, k):
    from evaluation.metrics import ranking

    ranked = [row["chunk_id"] for row in rows[:k]]
    gold = set().union(*groups.values())
    seen = set(ranked)
    groups_hit = sum(ids <= seen for ids in groups.values())
    articles = {loc for cid in gold if (loc := unit(chunks[cid])) and loc[1] == "article"}
    seen_articles = {unit(chunks[cid]) for cid in seen}
    return {metric: result["value"] for metric, result in ranking(ranked, dict.fromkeys(gold, 1), k).items()} | {
        "chunk_recall": len(gold & seen) / len(gold),
        "gold_group_recall": groups_hit / len(groups),
        "full_recall": int(groups_hit == len(groups)),
        "article_recall": len(articles & seen_articles) / len(articles) if articles else None,
    }


def call(retriever, args, mode, final_k, groups, chunks, cutoffs):
    telemetry = {}
    hits = retriever.retrieve(**args, retrieval_mode=mode, top_k=final_k, metrics=telemetry)
    rows = retriever.candidates
    assert [r["chunk_id"] for r in hits] == [r["chunk_id"] for r in rows[:final_k]]
    return {"telemetry": telemetry, "candidates": rows, "candidate_gold": evidence(rows, groups),
            "final_gold": evidence(rows[:final_k], groups),
            "scores": {str(k): score(rows, groups, chunks, k) for k in cutoffs}}


def experiment(retriever, base, args, width, final_k, groups, chunks, cutoffs, dense=None):
    retriever.config = replace(base, dense_top_k=width, bm25_top_k=width)
    modes = {}
    # Standalone modes have only one depth in their API. Retrieve the full
    # channel candidate list and apply the same final cutoff as for Hybrid.
    modes["dense"] = dense or call(retriever, args, "dense", width, groups, chunks, cutoffs)
    modes["bm25"] = call(retriever, args, "bm25", width, groups, chunks, cutoffs)
    for mode in ("hybrid", "hybrid_rerank"):
        modes[mode] = call(retriever, args, mode, final_k, groups, chunks, cutoffs)
    hybrid, reranked = (modes[mode]["candidates"] for mode in ("hybrid", "hybrid_rerank"))
    before = {r["chunk_id"]: r["rrf_rank"] for r in hybrid}
    after = {r["chunk_id"]: r["rrf_rank"] for r in reranked}
    for mode in ("dense", "bm25"):
        channel = sorted((r[f"{mode}_rank"], r["chunk_id"]) for r in hybrid if r[f"{mode}_rank"] is not None)
        assert [cid for _, cid in channel] == [r["chunk_id"] for r in modes[mode]["candidates"]]
        modes[mode]["final_gold"] = evidence(modes[mode]["candidates"][:final_k], groups)
    if before != after:
        raise RuntimeError("Cross-Encoder comparison requires identical RRF candidates and order")
    return modes


def replay_queries(retriever, base, cfg, question, source, groups, chunks, annotation):
    final_k = cfg["final_k"]
    width = cfg["replay_candidate_k"]
    retriever.config = replace(base, dense_top_k=width, bm25_top_k=width)
    calls, batches = [], []
    labels = cfg.get("objective_map", {}).get(question["question_id"], {})
    group_by_id = {g.group_id: g for g in annotation.expected_evidence_groups} if annotation else {}
    for batch in source["retrieved"]:
        qid = batch["subquery_id"]
        run = call(retriever, batch["queries"], "hybrid_rerank", final_k, groups, chunks, cfg["cutoffs"])
        ranking = run["candidates"]
        channels = {}
        for name in ("dense", "bm25", "rrf"):
            ordered = sorted((r for r in ranking if r[f"{name}_rank"] is not None),
                             key=lambda r: r[f"{name}_rank"])
            channels[name] = {"chunk_ids": [row["chunk_id"] for row in ordered],
                              "gold": evidence(ordered, groups)}
        entry = {"subquery_id": qid, "round": batch["round"], "queries": batch["queries"],
                 "channels": channels, "reranked": run, "historical_final_gold": evidence(batch["hits"], groups),
                 "historical_filters": batch["metrics"]["filters"]}
        if qid in labels and labels[qid] in group_by_id:
            group = group_by_id[labels[qid]]
            ranks = {r["chunk_id"]: r["rank"] for r in ranking}
            entry["assigned_draft_objective_gold"] = {
                "group_id": group.group_id, "reference": group.reference,
                "alternatives": [{cid: ranks.get(cid) for cid in alt} for alt in group.alternatives],
                "full_at_final_k": any(all(ranks.get(cid, final_k + 1) <= final_k for cid in alt)
                                       for alt in group.alternatives),
            }
        calls.append(entry)
        batches.append({"subquery_id": qid, "round": batch["round"],
                        "hits": [{**chunks[r["chunk_id"]], "rank": r["rank"]} for r in ranking[:final_k]]})
    union = {r["chunk_id"] for b in batches for r in b["hits"]}
    merges = {"union": sorted(union)}
    for label, cap in (("uncapped", None), ("production", AgentConfig().article_cap)):
        merges[label] = [row["chunk_id"] for row in round_robin(batches, [], article_cap=cap, top_k=final_k)]
    return {"strategy": cfg["replay_strategy"], "candidate_k": width, "final_k": final_k,
            "historical_plans": source["sub_queries"], "historical_status": source["status"],
            "historical_quality": source["quality"], "calls": calls,
            "merges": {name: {"chunk_ids": ids, "complete_groups": [ref for ref, gold in groups.items()
                                                                  if gold <= set(ids)]}
                       for name, ids in merges.items()}}


def summaries(cases, cutoffs, final_k, output):
    groups = defaultdict(list)
    for case in cases:
        for run in case["runs"]:
            for mode, result in run["modes"].items():
                for hop in ("all", case["query_type"]):
                    for cohort_name in ("all", case["cohort"]):
                        groups[cohort_name, case["language"], hop, run["input"], mode,
                               run["candidate_k"]].append(result)
    summary = []
    for (cohort_name, language, hop, variant, mode, width), rows in sorted(groups.items()):
        latency = percentiles([r["telemetry"]["total_ms"] for r in rows])
        for k in cutoffs:
            sampled = [r["scores"][str(k)] for r in rows]
            averages = {}
            for metric in sampled[0]:
                values = [r[metric] for r in sampled if r[metric] is not None]
                averages[metric] = mean(values) if values else None
            summary.append({"cohort": cohort_name, "language": language, "hop": hop, "input": variant,
                            "mode": mode, "candidate_k": width, "final_k": final_k, "k": k, "n": len(rows),
                            "candidate_full_recall": mean(all(g["complete"] for g in r["candidate_gold"].values())
                                                          for r in rows),
                            "candidate_count_mean": mean(len(r["candidates"]) for r in rows),
                            "p50_latency_ms": latency["p50"], "p95_latency_ms": latency["p95"],
                            **averages, "multi_hop_full_recall": averages["full_recall"] if hop == "multi_hop" else None,
                            "article_recall_n": sum(r["article_recall"] is not None for r in sampled)})
    with output.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(summary[0]))
        writer.writeheader()
        writer.writerows(summary)


def failure_cases(cases, final_k):
    failures = []
    comparisons = defaultdict(Counter)
    for case in cases:
        if case["query_type"] != "multi_hop":
            continue
        for run in case["runs"]:
            modes = run["modes"]
            dense, sparse, hybrid, reranked = (modes[m] for m in ("dense", "bm25", "hybrid", "hybrid_rerank"))
            group_causes = {}
            for ref, after in reranked["final_gold"].items():
                if after["complete"]:
                    continue
                pre = hybrid["final_gold"][ref]
                candidate = hybrid["candidate_gold"][ref]
                if not candidate["complete"]:
                    cause = "candidate_generation"
                elif pre["complete"]:
                    cause = "reranker_displaced"
                else:
                    cause = "outside_final_top_k_before_and_after_rerank"
                group_causes[ref] = {"cause": cause, "dense": dense["candidate_gold"][ref],
                                     "bm25": sparse["candidate_gold"][ref], "rrf_pool": candidate,
                                     "reranked_pool": reranked["candidate_gold"][ref], "final": after}
            if group_causes:
                failures.append({key: case[key] for key in ("question_id", "language", "cohort")} |
                                {"input": run["input"], "candidate_k": run["candidate_k"],
                                 "missing_groups": group_causes})
            scores = {m: r["scores"][str(final_k)]["full_recall"] for m, r in modes.items()}
            for first, second in (("dense", "hybrid"), ("hybrid", "hybrid_rerank")):
                key = (case["cohort"], case["language"], run["input"], run["candidate_k"], first, second)
                comparisons[key][scores[second] - scores[first]] += 1
    paired = []
    for (cohort_name, language, variant, width, before, after), counts in sorted(comparisons.items()):
        discordant = counts[1] + counts[-1]
        p = min(1., 2 * sum(comb(discordant, i) for i in range(min(counts[1], counts[-1]) + 1)) / 2 ** discordant)
        paired.append({"cohort": cohort_name, "language": language, "input": variant, "candidate_k": width,
                       "before": before, "after": after, "wins": counts[1], "losses": counts[-1],
                       "ties": counts[0], "paired_exact_p_unadjusted": p})
    return {"paired_multihop_top_k": paired, "failures": failures}


def run(cfg, args, corpus, chunks, selected, excluded, dev):
    final_k = positive(cfg["final_k"], "final_k")
    cutoffs = cfg["cutoffs"]
    if not cutoffs or sorted(set(cutoffs)) != cutoffs or min(cutoffs) < 1 or max(cutoffs) != final_k:
        raise ValueError("cutoffs must be unique, positive, sorted, and end at final_k")
    widths = cfg["candidate_k"]
    if not widths or len(set(widths)) != len(widths) or min(widths) < final_k:
        raise ValueError("Unique candidate depths must all be at least final_k")
    base = load_retrieval_config(ROOT / cfg["retrieval_config"])
    freeze(read_json(FIXTURES / "protocol.json"), base, corpus)
    translation = read_json(args.expansions)
    if not translation["complete"] or translation["rules_sha256"] != object_digest(cfg["expansion"]):
        raise ValueError("Expansion collection is incomplete or has different rules")
    for question in selected:
        if translation["queries"][question["question_id"]]["input_sha256"] != sha256(question["query_zh"].encode()).hexdigest():
            raise ValueError("Expansion input drift")
    historical_file = ROOT / cfg["agent_replay"]
    historical = read_json(historical_file)
    replay = {(r["question_id"], r["language"]): r for r in historical["runs"][cfg["replay_strategy"]]}
    inputs = [QUESTION_FILE, GOLD_FILE, args.config, ROOT / cfg["retrieval_config"], ROOT / cfg["holdout"],
              ROOT / cfg["agent_quality"], (ROOT / cfg["agent_quality"]).with_suffix(".manifest.json"),
              args.expansions, historical_file, FIXTURES / "protocol.json", base.manifest, index_path(base, corpus),
              ROOT / "docs/evaluations/stage_03_2_bilingual_results.json",
              ROOT / "docs/evaluations/stage_04_ablation_pilot.json"]
    args.output.mkdir(parents=True, exist_ok=False)
    manifest = provenance(base, corpus, AgentConfig(), None, "hybrid_rerank", ["retrieval"], cutoffs)
    manifest.update(started_at_utc=now(), complete=False, experiment_config=cfg, resolved_retriever=asdict(base),
                    excluded_question_ids=sorted(excluded),
                    input_sha256={str(p.resolve()): hash_file(p) for p in inputs},
                    retriever_code_sha256={p.name: hash_file(p) for p in sorted((ROOT / "src/regulens").glob("*.py"))},
                    experiment_script_sha256=hash_file(Path(__file__)),
                    expansion={key: value for key, value in translation.items() if key != "queries"},
                    replay_prompt_sha256=historical["prompt_sha256"])
    manifest["resolved_retriever"] = json.loads(json.dumps(manifest["resolved_retriever"], default=str))
    write_json(args.output / "manifest.json", manifest)
    started = perf_counter()
    cases = []
    counter = Counter()
    checkpoint = args.output / "partial_cases.jsonl"
    with ObservedRetriever(base) as retriever, checkpoint.open("x", encoding="utf-8") as partial:
        if retriever.corpus != corpus:
            raise RuntimeError("Active snapshot changed during startup")
        warmup = {}
        retriever.retrieve("EU AI Act", metrics=warmup, top_k=final_k)
        manifest["warmup"] = warmup
        manifest["dense_manifest"] = retriever._dense.manifest
        for question in selected:
            qid = question["question_id"]
            groups = gold_groups(question)
            for language in ("en", "zh"):
                text = question[f"query_{language}"]
                variants = {"original_en": text} if language == "en" else {
                    "expanded_zh": translation["queries"][qid]["query"],
                    "raw_zh": text, "oracle_en_for_zh": question["query_en"]}
                runs = []
                dense = {}
                for label, query in variants.items():
                    depths = widths if label in {"original_en", "expanded_zh"} else [cfg["chinese_diagnostic_candidate_k"]]
                    args_query = {"query": text, "sparse_query": query}
                    for width in depths:
                        result = experiment(retriever, base, args_query, width, final_k, groups, chunks, cutoffs,
                                            dense=dense.get(width))
                        dense[width] = result["dense"]
                        runs.append({"input": label, "sparse_query": query, "candidate_k": width,
                                     "sparse_tokens": tokenize(query),
                                     "sparse_tokens_in_index": sorted(set(tokenize(query)) & retriever._bm25.postings.keys()),
                                     "modes": result})
                        counter.update(result.keys())
                case = {key: question[key] for key in ("question_id", "query_type", "cohort")}
                case.update(language=language, question=text, gold_groups={ref: sorted(ids) for ref, ids in groups.items()},
                            runs=runs)
                if question["query_type"] == "multi_hop":
                    annotation = dev.get(f"{qid}-{language}")
                    case["replay"] = replay_queries(retriever, base, cfg, question, replay[qid, language],
                                                    groups, chunks, annotation)
                    for result in runs:
                        for mode in result["modes"].values():
                            mode["historical_gold_formula"] = historical_quality(mode["candidates"][:final_k],
                                                                                 question["mapping"])
                cases.append(case)
                partial.write(json.dumps(case, ensure_ascii=False) + "\n")
                partial.flush()
            print(f"{qid} ({len(cases) // 2}/{len(selected)})", flush=True)
    write_json(args.output / "cases.json", cases)
    summaries(cases, cutoffs, final_k, args.output / "summary.csv")
    write_json(args.output / "failures.json", failure_cases(cases, final_k))
    checkpoint.unlink()
    manifest.update(complete=True, finished_at_utc=now(), elapsed_seconds=perf_counter() - started,
                    case_count=len(cases), scored_mode_conditions=dict(counter),
                    input_fingerprint_sha256=object_digest(manifest["input_sha256"]),
                    output_sha256={name: hash_file(args.output / name)
                                   for name in ("cases.json", "summary.csv", "failures.json")})
    for path, digest in manifest["input_sha256"].items():
        if hash_file(Path(path)) != digest:
            raise RuntimeError(f"Input drift during experiment: {path}")
    write_json(args.output / "manifest.json", manifest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=ROOT / "evaluation/retriever_ablation.toml")
    parser.add_argument("--expansions", type=Path, required=True)
    parser.add_argument("--prepare-expansions", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    cfg = tomllib.loads(args.config.read_text(encoding="utf-8"))
    corpus = Corpus.active()
    chunks = {row["chunk_id"]: row for row in corpus.chunks()}
    selected, excluded, dev = cohort(cfg, corpus, chunks)
    if args.prepare_expansions:
        if args.expansions.exists():
            parser.error("Expansion output already exists")
        args.expansions.parent.mkdir(parents=True, exist_ok=True)
        expand_queries(cfg, selected, args.expansions)
    else:
        if args.output is None:
            parser.error("--output is required for retrieval")
        run(cfg, args, corpus, chunks, selected, excluded, dev)


if __name__ == "__main__":
    main()
