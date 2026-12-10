"""Run functional retrieval comparisons against manually reviewed Stage 02 passages."""
import argparse
from datetime import datetime, timezone
from importlib.metadata import version
import json
from pathlib import Path
from statistics import median
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from regulens.knowledge import CONSOLIDATED
from regulens.retrieval import MODES, Retriever
from regulens.retrieval_data import write_json

ROOT = Path(__file__).resolve().parents[1]
FIELDS = (
    "rank", "retrieval_method", "retrieval_score", "dense_rank", "dense_score",
    "bm25_rank", "bm25_score", "rrf_rank", "rrf_score", "reranker_score",
    "chunk_id", "article", "paragraph", "annex", "point", "celex", "language",
    "document_version", "source", "chunk_hash", "text",
)


def resolve_target(case, chunks):
    matches = [
        chunk for chunk in chunks
        if chunk["celex"] == CONSOLIDATED and case["evidence"].casefold()
        in " ".join(chunk["text"].split()).casefold()
        and all(chunk[key] == value for key, value in case["target"].items())
    ]
    if len(matches) != 1:
        raise ValueError(f"{case['id']}: expected one reviewed source passage, found {len(matches)}")
    return matches[0]


def run_case(retriever, case, variant, query_args, target):
    runs = []
    for mode in MODES:
        metrics = {}
        results = retriever.retrieve(retrieval_mode=mode, metrics=metrics, **query_args)
        if any(result[key] != value for result in results for key, value in metrics["filters"].items()):
            raise RuntimeError(f"{case['id']}: {mode} returned results outside the applied filter")
        runs.append({
            "mode": mode, "metrics": metrics,
            "expected_rank": next((row["rank"] for row in results if row["chunk_id"] == target["chunk_id"]), None),
            "results": [{key: row[key] for key in FIELDS} for row in results],
        })
    return {
        "id": case["id"], "variant": variant, "original_question": case["query"],
        "expected": {"chunk_id": target["chunk_id"], **case["target"], "evidence": case["evidence"]},
        "runs": runs,
    }


def summarize(cases):
    summary = {}
    for variant in dict.fromkeys(case["variant"] for case in cases):
        summary[variant] = {}
        for mode in MODES:
            runs = [run for case in cases if case["variant"] == variant
                    for run in case["runs"] if run["mode"] == mode]
            warm = [run["metrics"]["total_ms"] for run in runs
                    if not any(run["metrics"].get(key, {}).get("model_load_ms", 0)
                               for key in ("embedding", "reranker"))]
            summary[variant][mode] = {
                "questions": len(runs),
                "hit_at_1": sum(run["expected_rank"] == 1 for run in runs),
                "hit_at_k": sum(run["expected_rank"] is not None for run in runs),
                "median_warm_ms": median(warm) if warm else None,
            }
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "data/retrieval/evaluation.json")
    args = parser.parse_args()
    cases = json.loads((ROOT / "tests/fixtures/stage_03_questions.json").read_text(encoding="utf-8"))
    report = {
        "started_at_utc": datetime.now(timezone.utc).isoformat(),
        "versions": {package: version(package) for package in ("qdrant-client", "torch", "transformers", "safetensors")},
        "cases": [],
    }
    start = time.perf_counter()
    with Retriever() as retriever:
        chunks = retriever.corpus.chunks()
        for case in cases:
            target = resolve_target(case, chunks)
            variants = {"direct": {"query": case["query"]}}
            if "english" in case:
                variants["english"] = {"query": case["english"]}
                variants["split"] = {"query": case["query"], "sparse_query": case["english"]}
            if case["id"] == "article_6_2":
                variants["filtered"] = {"query": case["query"], "article_filter": 6,
                                        "metadata_filter": {"paragraph": 2, "language": "EN"}}
            if case["id"] == "annex_iii":
                variants["filtered"] = {"query": case["query"], "metadata_filter": {"annex": 3, "CELEX": CONSOLIDATED}}
            for variant, arguments in variants.items():
                report["cases"].append(run_case(retriever, case, variant, arguments, target))
                print(f"{case['id']} / {variant}: all four modes recorded", file=sys.stderr, flush=True)
        report["dense_manifest"] = retriever._dense.manifest
        report["top_k"] = retriever.config.top_k
    report["total_ms"] = (time.perf_counter() - start) * 1000
    report["summary"] = summarize(report["cases"])
    write_json(args.output, report)
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    main()
