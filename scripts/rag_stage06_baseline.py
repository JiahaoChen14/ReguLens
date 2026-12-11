"""Replay the 26 multihop tracks against the historical collection using read-only queries."""

import argparse
import os
import json
import platform
import subprocess
from importlib.metadata import version

from pathlib import Path

import retriever_ablation as historical

ROOT = historical.ROOT
FIRST = ROOT / "evaluation/runs/retriever_round1/measured"
OUT = Path(os.environ.get("REGULENS_STAGE06_OUTPUT", ROOT / "evaluation/runs/rag_stage06")).resolve()


def run(output):
    config = historical.load_retrieval_config(ROOT / "config/retrieval.toml")
    manifest = historical.read_json(FIRST / "manifest.json")
    cases = historical.read_json(FIRST / "cases.json")
    for path, digest in manifest["input_sha256"].items():
        if historical.hash_file(Path(path)) != digest:
            raise RuntimeError(f"Historical input changed: {path}")
    if historical.hash_file(FIRST / "cases.json") != manifest["output_sha256"]["cases.json"]:
        raise RuntimeError("Historical rankings changed")
    from regulens.retrieval_models import model_revision

    if (
        model_revision(config.reranker.path, "model.safetensors")
        != manifest["retrieval"]["reranker"]["revision_sha256"]
    ):
        raise RuntimeError("Reranker fingerprint changed")
    provenance = {
        "commit": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "dependencies": {p: version(p) for p in ("torch", "transformers", "qdrant-client")},
        "historical_manifest_sha256": historical.hash_file(FIRST / "manifest.json"),
        "historical_retrieval": manifest["retrieval"],
        "started": historical.now(),
    }
    with historical.ObservedRetriever(config) as retrieval:
        chunks = {c["chunk_id"]: c for c in retrieval.corpus.chunks()}
        retrieval._dense.verify(list(chunks.values()))
        retrieval.retrieve("EU AI Act", top_k=10)
        with (output / "baseline.jsonl").open("x", encoding="utf8") as stream:
            for case in cases:
                if case["query_type"] != "multi_hop":
                    continue
                label = "expanded_zh" if case["language"] == "zh" else "original_en"
                (old,) = [r for r in case["runs"] if r["input"] == label and r["candidate_k"] == 20]
                groups = {g: set(ids) for g, ids in case["gold_groups"].items()}
                args = {"query": case["question"], "sparse_query": old["sparse_query"]}
                modes = historical.experiment(retrieval, config, args, 20, 10, groups, chunks, [10])
                matches = {}
                for mode, result in modes.items():
                    ids = lambda rows: [r["chunk_id"] for r in rows]
                    matches[mode] = ids(result["candidates"]) == ids(old["modes"][mode]["candidates"])
                record = {k: case[k] for k in ("question_id", "language", "cohort", "gold_groups")}
                record.update(args=args, matches=matches, modes=modes)
                stream.write(json.dumps(record, ensure_ascii=False) + "\n")
                stream.flush()
                print(case["question_id"], case["language"], matches, flush=True)
    rows = [json.loads(line) for line in (output / "baseline.jsonl").read_text(encoding="utf8").splitlines()]
    provenance.update(
        finished=historical.now(),
        tracks=len(rows),
        passed=len(rows) == 26 and all(all(r["matches"].values()) for r in rows),
    )
    historical.write_json(output / "baseline_manifest.json", provenance)
    if not provenance["passed"]:
        raise RuntimeError("Historical candidate order differs")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUT)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    run(args.output)


if __name__ == "__main__":
    main()
