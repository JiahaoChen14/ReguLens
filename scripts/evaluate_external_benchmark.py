"""Prepare and run the frozen Stage 03.2 paired English/Chinese retrieval benchmark."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from importlib.metadata import version
import json
from math import floor, log2
from pathlib import Path
from statistics import mean
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from regulens.external_benchmark import prepare, read_json
from regulens.retrieval import MODES, Retriever
from regulens.retrieval_config import load_retrieval_config
from regulens.retrieval_data import Corpus, hash_file, write_json
from regulens.retrieval_models import model_revision

ROOT = Path(__file__).resolve().parents[1]
EXTERNAL = ROOT / "data/evaluation/external"
ORIGINAL = EXTERNAL / "eu_ai_act_qa_original"
BILINGUAL = EXTERNAL / "eu_ai_act_qa_bilingual"
FIXTURES = ROOT / "tests/fixtures/external_benchmark"
OUTPUT = ROOT / "docs/evaluations/stage_03_2_bilingual_results.json"
TRACKS = ("en", "zh")
HIT_FIELDS = (
    "rank", "retrieval_score", "dense_rank", "dense_score", "bm25_rank", "bm25_score",
    "rrf_rank", "rrf_score", "reranker_score", "chunk_id", "chunk_hash",
    "celex", "article", "paragraph", "annex", "point", "subpoint", "definition", "structure_path",
)


def query_args(case, track):
    text = case[f"query_{track}"]
    return {"query": text, "dense_query": text, "sparse_query": case["query_en"], "rerank_query": text}


def grade(chunk_ids, references, query_type):
    required = {ref["gold_ref"]: {c["chunk_id"] for c in ref["chunks"]} for ref in references}
    gold = set().union(*required.values())
    if not gold or any(not ids for ids in required.values()):
        raise ValueError("Only fully mapped answerable questions may be graded")
    ranks = {chunk_id: i for i, chunk_id in enumerate(chunk_ids, 1)}
    binary = [chunk_id in gold for chunk_id in chunk_ids]
    first = next((i for i, hit in enumerate(binary[:10], 1) if hit), None)
    dcg = sum(hit / log2(rank + 1) for rank, hit in enumerate(binary[:10], 1))
    ideal = sum(1 / log2(rank + 1) for rank in range(1, min(10, len(gold)) + 1))
    metrics = {"mrr@10": 1 / first if first else 0.0, "precision@5": sum(binary[:5]) / 5, "ndcg@10": dcg / ideal}
    if query_type == "single_hop":
        metrics.update({f"hit_rate@{k}": int(any(binary[:k])) for k in (1, 3, 5)})
    if query_type == "multi_hop":
        for k in (5, 10):
            count = sum(all(ranks.get(chunk_id, k + 1) <= k for chunk_id in ids) for ids in required.values())
            metrics[f"recall@{k}"] = count / len(required)
            metrics[f"full_recall@{k}"] = int(count == len(required))
    return metrics


def percentiles(values):
    ordered = sorted(values)
    result = {"n": len(ordered)}
    for label, fraction in (("min", 0), ("p50", 0.5), ("p95", 0.95), ("max", 1)):
        pos = fraction * (len(ordered) - 1)
        low = floor(pos)
        result[label] = (ordered[low] + (pos - low) * (ordered[min(low + 1, len(ordered) - 1)] - ordered[low])
                         if ordered else None)
    return result


def summarize(cases):
    summary = {}
    for mode in MODES:
        summary[mode] = {}
        for track in TRACKS:
            slots = [(case["query_type"], case["runs"][mode][track]) for case in cases if case["runs"]]
            scored = [run["quality"] for _, run in slots if run["quality"] is not None]
            diagnostic = [run for kind, run in slots if kind == "unanswerable"]
            summary[mode][track] = {
                "overall": {key: mean(row[key] for row in scored) for key in ("precision@5", "ndcg@10")},
                "latency_ms": percentiles([run["telemetry"]["total_ms"] for _, run in slots]),
                "unanswerable": {
                    "questions": len(diagnostic),
                    "empty_rankings": sum(not run["hits"] for run in diagnostic),
                    "top1_score": percentiles([run["hits"][0]["retrieval_score"] for run in diagnostic if run["hits"]]),
                    "top10_scores": percentiles([h["retrieval_score"] for run in diagnostic for h in run["hits"]]),
                    "latency_ms": percentiles([run["telemetry"]["total_ms"] for run in diagnostic]),
                },
            }
            for kind in ("single_hop", "multi_hop"):
                group = [run["quality"] for query_type, run in slots if query_type == kind]
                summary[mode][track][kind] = {
                    "questions": len(group),
                    **{key: mean(row[key] for row in group) for key in group[0]
                       if key not in ("precision@5", "ndcg@10")},
                }
    return summary


def compare_pairs(cases):
    result = {}
    for mode in MODES:
        changes = {}
        for kind, key in (("single_hop", "hit_rate@5"), ("multi_hop", "full_recall@10")):
            deltas = [case["runs"][mode]["zh"]["quality"][key] - case["runs"][mode]["en"]["quality"][key]
                      for case in cases if case["query_type"] == kind and case["runs"]]
            counts = Counter(deltas)
            changes[key] = {"pairs": len(deltas), "zh_only": counts[1], "en_only": counts[-1],
                            "ties": counts[0], "zh_minus_en": mean(deltas)}
        result[mode] = changes
    return result


def run_query(retriever, case, mapping, mode, track, top_k):
    telemetry = {}
    rows = retriever.retrieve(**query_args(case, track), retrieval_mode=mode, top_k=top_k, metrics=telemetry)
    refs_by_chunk = {}
    for ref in mapping["references"]:
        for chunk in ref["chunks"]:
            refs_by_chunk.setdefault(chunk["chunk_id"], []).append(ref["gold_ref"])
    hits = []
    for row in rows:
        refs = refs_by_chunk.get(row["chunk_id"], []) if mapping["status"] == "mapped" else None
        hits.append({**{key: row[key] for key in HIT_FIELDS}, "matched_gold_refs": refs,
                     "gold_hit": bool(refs) if refs is not None else None})
    chunk_ids = [row["chunk_id"] for row in hits]
    if len(set(chunk_ids)) != len(chunk_ids) or [row["rank"] for row in hits] != list(range(1, len(hits) + 1)):
        raise ValueError(f"Invalid ranking for {case['question_id']} / {mode} / {track}")
    quality = (grade(chunk_ids, mapping["references"], case["query_type"])
               if mapping["status"] == "mapped" else None)
    return {"telemetry": telemetry, "hits": hits, "quality": quality}


def freeze(protocol, config, corpus):
    actual = {
        **corpus.identity,
        **{key: getattr(config, key) for key in ("dense_top_k", "bm25_top_k", "rrf_k")},
        **{key: {field: getattr(getattr(config, key), field) for field in ("name", "batch_size", "max_length")}
           for key in ("embedding", "reranker")},
    }
    if any(protocol[key] != value for key, value in actual.items()):
        raise ValueError("Active Stage 03 configuration or corpus differs from protocol.json")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prepare-only", action="store_true", help="Regenerate paired data and mapping without inference.")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args()
    protocol = read_json(FIXTURES / "protocol.json")
    corpus = Corpus.active()
    config = load_retrieval_config()
    freeze(protocol, config, corpus)
    manifest, paired, mappings = prepare(ORIGINAL, BILINGUAL, FIXTURES, corpus.chunks())
    if manifest["corpus_celex"] != protocol["celex"]:
        raise ValueError("Unexpected benchmark CELEX")
    write_json(ORIGINAL / "provenance.json", manifest)
    write_json(BILINGUAL / "questions.json", paired)
    write_json(BILINGUAL / "gold_mapping.json", {"corpus": corpus.identity, "cases": mappings})
    counts = dict(Counter(row["status"] for row in mappings))
    print(f"Prepared {len(paired)} unique pairs: {counts}", flush=True)
    if args.prepare_only:
        return
    revisions = {
        "embedding_revision_sha256": model_revision(config.embedding.path, "pytorch_model.bin"),
        "reranker_revision_sha256": model_revision(config.reranker.path, "model.safetensors"),
    }
    if any(protocol[key] != value for key, value in revisions.items()):
        raise ValueError("Local model files differ from the frozen benchmark checkpoints")
    cases = [{"question_id": q["question_id"], "query_type": q["query_type"], "mapping_status": m["status"],
              "gold_chunk_ids": m["gold_chunk_ids"], "runs": {}}
             for q, m in zip(paired, mappings, strict=True)]
    started_at = datetime.now(timezone.utc).isoformat()
    start = perf_counter()
    warmup = {"query_en": "AI risk management lifecycle", "query_zh": "AI 风险管理生命周期"}
    with Retriever(config) as retriever:
        if retriever.corpus != corpus:
            raise ValueError("Snapshot switched after benchmark preparation")
        warmups = {}
        for mode in MODES:
            warmups[mode] = {}
            for track in TRACKS:
                telemetry = {}
                retriever.retrieve(**query_args(warmup, track), retrieval_mode=mode,
                                   top_k=protocol["top_k"], metrics=telemetry)
                warmups[mode][track] = telemetry
            for index, (question, mapping, case) in enumerate(zip(paired, mappings, cases, strict=True)):
                if mapping["status"] not in {"mapped", "diagnostic"}:
                    continue
                order = TRACKS if index % 2 == 0 else TRACKS[::-1]
                case["runs"][mode] = {
                    track: run_query(retriever, question, mapping, mode, track, protocol["top_k"]) for track in order
                }
                if mode == "bm25":
                    en, zh = (case["runs"][mode][track]["hits"] for track in TRACKS)
                    if en != zh:
                        raise ValueError(f"BM25 paired rankings differ for {case['question_id']}")
            print(f"Completed {mode}", flush=True)
        dense_manifest = retriever._dense.manifest
        qdrant = retriever._dense.client.info().model_dump()
    report = {
        "started_at_utc": started_at, "total_ms": (perf_counter() - start) * 1000,
        "policy": protocol, "dataset": manifest, "counts": counts,
        "input_sha256": {file.name: hash_file(file) for file in (
            *sorted(FIXTURES.glob("*.json")), BILINGUAL / "questions.json",
            BILINGUAL / "gold_mapping.json", ROOT / "tests/fixtures/stage_03_questions.json",
        )},
        "versions": {package: version(package) for package in ("qdrant-client", "torch", "transformers", "safetensors")},
        "qdrant": qdrant, "dense_manifest": dense_manifest, "model_revisions": revisions,
        "warmups": warmups, "summary": summarize(cases), "paired_comparison": compare_pairs(cases), "cases": cases,
    }
    write_json(args.output, report)
    print(f"Recorded {sum(len(tracks) for c in cases for tracks in c['runs'].values())} calls at {args.output}")


if __name__ == "__main__":
    main()
