"""Run the frozen question-only retrieval benchmark and score with Stage 07 metrics."""
import argparse
import json
from dataclasses import replace
from pathlib import Path
from statistics import mean
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
STAGE07 = ROOT / "evaluation/runs/external_rag_benchmark"
FROZEN = ROOT / "evaluation/runs/retriever_round1/measured/cases.json"
QUESTIONS = ROOT / "evaluation/runs/rag_stage06/questions_only.json"
BASELINE = "reg_common_4096"
STAGES = {"candidate": (100, "Candidate Failure"), "reranker": (20, "Reranker Failure"),
          "final": (10, "Final Selection Failure")}
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(STAGE07 / "reproduction"))

from assemble import scores
from regulens.retrieval import Retriever
from regulens.retrieval_config import load_retrieval_config
from regulens.retrieval_data import hash_file, write_json
from regulens.retrieval_models import model_revision
from regulens.bm25 import index_path


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def lines(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream]


def emit(stream, row):
    stream.write(json.dumps(row, ensure_ascii=False) + "\n")
    stream.flush()


def key(row):
    return row["question_id"], row["language"]


def summary(rows):
    result = {}
    for stage in STAGES:
        metrics = [row["metrics"][stage] for row in rows]
        result[stage] = dict(full_tracks=sum(metric["full_recall"] for metric in metrics),
                             **{field: mean(metric[field] for metric in metrics)
                                for field in ("chunk_recall", "mrr", "ndcg")})
    return result


def verify_atomic(output):
    from retriever_ablation import ObservedRetriever

    historical = read(FROZEN.with_name("manifest.json"))
    if hash_file(FROZEN) != historical["output_sha256"]["cases.json"]:
        raise ValueError("Historical ranking fingerprint differs")
    config = load_retrieval_config()
    config = replace(config, structural=replace(config.structural, enabled=False),
                     dense_top_k=20, bm25_top_k=20)
    revision = model_revision(config.reranker.path, "model.safetensors")
    if revision != historical["retrieval"]["reranker"]["revision_sha256"]:
        raise ValueError("Historical reranker fingerprint differs")
    output.mkdir(parents=True, exist_ok=True)
    checks = []
    with ObservedRetriever(config) as engine:
        chunks = engine.corpus.chunks()
        engine._dense.verify(chunks)
        if engine._bm25.payloads != {row["chunk_id"]: row for row in chunks}:
            raise ValueError("Atomic BM25 payloads differ from the pinned snapshot")
        hashes = historical["input_sha256"]
        for path in (config.manifest, index_path(config, engine.corpus)):
            expected, = [digest for old_path, digest in hashes.items() if Path(old_path).name == path.name]
            if hash_file(path) != expected:
                raise ValueError(f"Historical atomic index fingerprint differs: {path}")
        for case in read(FROZEN):
            if case["query_type"] != "multi_hop":
                continue
            label = "expanded_zh" if case["language"] == "zh" else "original_en"
            prior, = [row for row in case["runs"] if row["input"] == label and row["candidate_k"] == 20]
            for mode in ("dense", "bm25", "hybrid", "hybrid_rerank"):
                engine.retrieve(case["question"], sparse_query=prior["sparse_query"], retrieval_mode=mode,
                                top_k=20 if mode in {"dense", "bm25"} else 10)
                expected = [row["chunk_id"] for row in prior["modes"][mode]["candidates"]]
                actual = [row["chunk_id"] for row in engine.candidates]
                checks.append(dict(question_id=case["question_id"], language=case["language"],
                                   mode=mode, matches=actual == expected, ranking=actual))
    matches = sum(row["matches"] for row in checks)
    write_json(output / "atomic_regression.json", dict(matched=matches, total=len(checks), checks=checks))
    if matches != 104 or len(checks) != 104:
        raise ValueError(f"Atomic regression passed {matches}/{len(checks)}")
    print(f"Atomic regression: {matches}/{len(checks)} full ranking sequences")


def mapping(engine, gold):
    # Stage 07 already assigns each frozen ReguLens ID its full evidence span.
    # Structural passages carry exact whole-atom source spans, including repeated leads.
    spans = {cid: {cid: [(0, 1)]} for cid in gold}
    for cid, passage in engine._structural_bm25.payloads.items():
        overlaps = set(passage["atomic_chunk_ids"]) & gold
        if overlaps:
            spans[cid] = {atom: [(0, 1)] for atom in overlaps}
    return spans, dict.fromkeys(gold, 1)


def run(output):
    output.mkdir(parents=True, exist_ok=True)
    questions = read(QUESTIONS)
    if len(questions) != 13 or any(set(languages) != {"en", "zh"} for languages in questions.values()):
        raise ValueError("Expected 13 frozen bilingual questions")
    config = load_retrieval_config()
    config = replace(config, structural=replace(config.structural, enabled=True, ce_query_mode="target_query"))

    with Retriever(config) as engine:
        with (output / "retrieval_traces.jsonl").open("x", encoding="utf-8") as stream:
            for qid, tracks in questions.items():
                for language, question in tracks.items():
                    trace = {}
                    start = perf_counter()
                    final = engine.retrieve(question, top_k=10, metrics=trace)
                    emit(stream, dict(question_id=qid, language=language, question=question,
                                      final=final, **trace))
                    print(qid, language, round(perf_counter() - start, 2), flush=True)

        stage07_manifest = read(STAGE07 / "manifest.json")
        frozen_digest = stage07_manifest["inputs"][str(FROZEN.relative_to(ROOT.parent))]
        if hash_file(FROZEN) != frozen_digest:
            raise ValueError("Frozen evaluation tracks have changed since Stage 07")
        cases = {key(case): case for case in read(FROZEN) if case["query_type"] == "multi_hop"}
        gold = {cid for case in cases.values() for ids in case["gold_groups"].values() for cid in ids}
        source_gold = read(STAGE07 / "reproduction/evidence_mapping.json")["gold"]
        if len(cases) != 26 or len(gold) != 21 or gold != source_gold.keys():
            raise ValueError("Unexpected frozen tracks or evidence IDs")
        if set(cases) != {(qid, lang) for qid, tracks in questions.items() for lang in tracks}:
            raise ValueError("Question book and frozen tracks differ")
        base = {key(row): row for row in lines(STAGE07 / "cases.jsonl") if row["method"] == BASELINE}
        spans, sizes = mapping(engine, gold)
        outcomes = []
        with (output / "cases.jsonl").open("x", encoding="utf-8") as stream:
            for trace in lines(output / "retrieval_traces.jsonl"):
                case = cases[key(trace)]
                if trace["question"] != case["question"]:
                    raise ValueError(f"Frozen question text differs: {key(trace)}")
                groups = case["gold_groups"]
                required = {cid for ids in groups.values() for cid in ids}
                metrics, ranks = {}, {}
                stages = {stage: trace[name] for stage, name in
                          (("candidate", "candidate"), ("reranker", "ranking"), ("final", "final"))}
                for stage, (k, _) in STAGES.items():
                    order = [(row["chunk_id"], None) for row in stages[stage][:k]]
                    metrics[stage], ranks[stage] = scores(order, required, spans, sizes, k)
                full_order = [(row["chunk_id"], None) for row in stages["reranker"]]
                _, full_ranks = scores(full_order, required, spans, sizes, len(full_order))
                target_ranks = {objective: scores(
                    [(row["chunk_id"], None) for row in target["ranking"]],
                    required, spans, sizes, len(target["ranking"]),
                )[1] for objective, target in trace["target_rankings"].items()}
                failures = {cid: next((label for name, (_, label) in STAGES.items()
                                       if ranks[name][cid] is None), None) for cid in sorted(required)}
                result = dict(question_id=trace["question_id"], language=trace["language"],
                              gold_groups=groups, metrics=metrics, gold_ranks=ranks,
                              full_ce_ranks=full_ranks, target_ce_ranks=target_ranks,
                              first_missing=failures, body_tokens=trace["body_tokens"],
                              baseline=base[key(trace)])
                outcomes.append(result)
                emit(stream, result)

        by_stage = summary(outcomes)
        historical = summary([row["baseline"] for row in outcomes])
        gains = [key(row) for row in outcomes if row["metrics"]["final"]["full_recall"]
                 > row["baseline"]["metrics"]["final"]["full_recall"]]
        losses = [key(row) for row in outcomes if row["metrics"]["final"]["full_recall"]
                  < row["baseline"]["metrics"]["final"]["full_recall"]]
        write_json(output / "summary.json", dict(tracks=len(outcomes), unique_gold=len(gold),
                   baseline_method=BASELINE, baseline=historical, dual_index=by_stage,
                   final_gains=gains, final_losses=losses))
        write_json(output / "manifest.json", dict(
            frozen_cases_sha256=frozen_digest, questions_sha256=hash_file(QUESTIONS),
            baseline_cases_sha256=hash_file(STAGE07 / "cases.jsonl"),
            evidence_mapping_sha256=hash_file(STAGE07 / "reproduction/evidence_mapping.json"),
            scorer_sha256=hash_file(STAGE07 / "reproduction/assemble.py"),
            atomic_index=engine._dense.manifest, structural_index=engine._structural_dense.manifest,
            reranker_revision=model_revision(config.reranker.path, "model.safetensors"),
            candidate_k=100, final_k=10, body_tokens=4096, rrf_k=config.rrf_k,
            ce_query_mode=config.structural.ce_query_mode,
        ))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--verify-atomic", action="store_true")
    args = parser.parse_args()
    (verify_atomic if args.verify_atomic else run)(args.output)
