"""Run a controlled Stage 02 cross-reference diagnostic from fixed seed chunks."""

import argparse
from hashlib import sha256
from pathlib import Path
from time import perf_counter

from regulens.agent_retrieval import SnapshotEvidence, round_robin
from regulens.retrieval_data import Corpus, write_json

from .diagnostics import cross_observations


def main():
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument("--seed", action="append", required=True, help="Known source chunk ID")
    command.add_argument("--max-chunks", type=int, default=6)
    command.add_argument("--max-depth", type=int, default=2)
    command.add_argument("--per-reference", type=int, default=2)
    command.add_argument("--output", type=Path, required=True)
    args = command.parse_args()
    if min(args.max_chunks, args.max_depth, args.per_reference) < 1:
        command.error("Budgets must be positive")
    if len(set(args.seed)) != len(args.seed):
        command.error("Seed IDs must be unique")
    corpus = Corpus.active()
    chunks = {row["chunk_id"]: row for row in corpus.chunks()}
    if not set(args.seed) <= chunks.keys():
        command.error("Unknown seed ID in the current snapshot")
    store = SnapshotEvidence(corpus.path)
    before = [chunks[seed] for seed in args.seed]
    started = perf_counter()
    edges = store.expand(before, "q1", [], max_chunks=args.max_chunks, max_depth=args.max_depth,
                         per_reference=args.per_reference)
    elapsed_ms = (perf_counter() - started) * 1000
    hits = [dict(row, rank=i) for i, row in enumerate(before, 1)]
    after = round_robin([{"subquery_id": "q1", "round": 1, "hits": hits}], edges,
                        top_k=len(before) + args.max_chunks, article_cap=None)
    state = {"execution_trace": [
        {"node": "seed", "merged_chunk_ids": args.seed},
        {"node": "cross", "merged_chunk_ids": [r["chunk_id"] for r in after],
         "cross_reference_chunks": edges, "duration_ms": elapsed_ms},
    ]}
    result = {"kind": "controlled_cross_reference_probe", "knowledge_snapshot": corpus.identity,
              "probe_sha256": sha256(Path(__file__).read_bytes()).hexdigest(), "seed_chunks": before,
              "limits": {"max_chunks": args.max_chunks, "max_depth": args.max_depth,
                         "per_reference": args.per_reference}, "retriever_calls": 0, "llm_calls": 0,
              "observations": cross_observations(state, store, chunks)}
    # Reserve a new output to preserve prior experiments.
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.touch(exist_ok=False)
    write_json(args.output, result)
    print(f"{len(edges)} snapshot-resolved edges in {args.output}")


if __name__ == "__main__":
    main()
