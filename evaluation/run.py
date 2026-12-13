"""Capture or replay ReguLens evaluation from the project root."""

import argparse
from contextlib import ExitStack
from dataclasses import replace
from datetime import datetime, timezone
import json
from pathlib import Path
from time import perf_counter
import tomllib

from qdrant_client.http.exceptions import ApiException

from regulens.agent import AgentConfig, ReguLensAgent
from regulens.agent_model import ChatModel
from regulens.agent_retrieval import SnapshotEvidence
from regulens.retrieval import MODES, Retriever
from regulens.retrieval_config import load_retrieval_config
from regulens.retrieval_data import Corpus, hash_file, write_json

from .dataset import load_dataset, release_corpus, select_cases
from .diagnostics import corrective_observation, cross_observations, expansion_runs
from .generation import generation_observation
from .replay import STAGES, load_replay
from .report import export
from .reviews import RunReviews
from .scoring import evaluate, flag_bilingual_gaps
from .settings import case_digest, code_hashes, dataset_identity, provenance, versions


DEFAULT_DATASET = Path("evaluation/datasets/agent_quality_v1.jsonl")


def parser():
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument("--dataset", type=Path, default=DEFAULT_DATASET)
    command.add_argument("--split", choices=("dev", "test"), default="dev")
    command.add_argument("--stage", action="append", choices=(*STAGES, "all"))
    command.add_argument("--capture-draft", action="store_true", help="Collect development traces without scoring")
    command.add_argument("--validate", action="store_true", help="Validate source links and dataset manifest")
    command.add_argument("--id", dest="question_ids", action="append", default=[])
    command.add_argument("--diagnostic", choices=("corrective", "cross_reference", "incomplete_evidence"))
    command.add_argument("--output", type=Path)
    command.add_argument("--config", type=Path, help="Experiment TOML with optional [agent] budget overrides")
    command.add_argument("--retrieval-config", type=Path)
    command.add_argument("--profile", choices=("stage10-c", "configured"),
                         help="Agent capture defaults to Stage 10 C; configured uses existing retrieval settings")
    command.add_argument("--mode", choices=MODES, default="hybrid_rerank")
    command.add_argument("--strategy", choices=("C", "D", "E"), default="E")
    command.add_argument("--provider", choices=("ollama", "openai_compatible"))
    command.add_argument("--cutoffs", default="1,3,5,10")
    command.add_argument("--replay", type=Path, help="Reuse a complete observations.json")
    command.add_argument("--judge", action=argparse.BooleanOptionalAction, default=None,
                         help="Use the configured Judge; replay defaults to offline")
    command.add_argument("--rebind", type=Path, help="Explicit Dev Gold rebinding authorization JSON for --replay")
    command.add_argument("--reviews", type=Path, help="Independent human labels for the replayed observations")
    return command


def stage10_c(config):
    return replace(config, target_planner="bilingual", evidence_recovery=True,
                   structural=replace(config.structural, enabled=True, ce_query_mode="target_query"))


def observe(case, stages, retriever, agent, strategy, cutoffs, mode, chunks, config):
    started = perf_counter()
    row = {"question_id": case.question_id, "case_sha256": case_digest(case),
           "expected": case.model_dump(mode="json"), "errors": {}}
    if "retrieval" in stages:
        try:
            metrics = {}
            hits = retriever.retrieve(case.question, retrieval_mode=mode, top_k=max(cutoffs), metrics=metrics)
            row["retrieval"] = {"hits": hits, "metrics": metrics}
        except (RuntimeError, ValueError, OSError, ApiException) as exc:
            row["errors"]["retrieval"] = type(exc).__name__
    if agent:
        agent_started = perf_counter()
        try:
            retrieval_only = not bool(stages & {"generation", "citation", "refusal"})
            row["agent"] = state = agent.invoke(case.question, strategy=strategy, retrieval_only=retrieval_only)
        except (RuntimeError, ValueError, OSError, ApiException) as exc:
            row["errors"]["agent"] = type(exc).__name__
        else:
            row["agent_wall_ms"] = (perf_counter() - agent_started) * 1000
            if "planning" in stages and state["status"] != "error":
                try:
                    row["expansion"] = expansion_runs(retriever, state, config["top_k"])
                except (RuntimeError, ValueError, OSError, ApiException) as exc:
                    row["errors"]["expansion_baseline"] = type(exc).__name__
            if "corrective" in stages:
                row["corrective"] = corrective_observation(state, config, observed_selection=True)
            if "cross_reference" in stages:
                row["cross_reference"] = cross_observations(state, agent.evidence, chunks)
            if "generation" in stages:
                row.update(generation_observation(state))
    row["duration_ms"] = (perf_counter() - started) * 1000
    return row


def usage(rows):
    agent = [row["agent"] for row in rows if row.get("agent")]
    return {"agent_llm_calls": sum(row.get("llm_calls", 0) for row in agent),
            "agent_retriever_calls": sum(row.get("retriever_calls", 0) for row in agent),
            "standalone_retrieval_calls": sum(bool(row.get("retrieval"))
                                              + ((row.get("expansion") or {}).get("control_calls", 1)
                                                 if row.get("expansion") else 0) for row in rows),
            "tokens_reported_calls": sum(row.get("token_usage", {}).get("reported_calls", 0) for row in agent),
            "tokens": {key: sum(values) if (values := [v for r in agent
                                                      if (v := r.get("token_usage", {}).get(key)) is not None]) else None
                       for key in ("input", "output")},
            "observations_total_latency_ms": sum(row["duration_ms"] for row in rows
                                                 if row.get("duration_ms") is not None)}


def main(argv=None):
    command = parser()
    args = command.parse_args(argv)
    corpus = release_corpus(args.dataset) if args.validate or args.replay else Corpus.active()
    chunks = {r["chunk_id"]: r for r in corpus.chunks()}
    release, cases = load_dataset(args.dataset, corpus, chunks)
    if args.validate:
        counts = {split: {status: sum(c.split == split and c.verification_status == status for c in cases)
                          for status in ("Draft", "Human Verified", "Adjudicated")} for split in ("dev", "test")}
        print(json.dumps({"release": release.dataset_version, "rows": len(cases), "splits": counts}))
        return 0
    if args.reviews and not args.replay:
        command.error("--reviews requires --replay")
    if args.rebind and not args.replay:
        command.error("--rebind requires --replay")
    if args.reviews and args.capture_draft:
        command.error("Apply human reviews after releasing the reviewed dataset")
    try:
        selected = select_cases(cases, args.split, args.capture_draft, args.question_ids, args.diagnostic)
    except ValueError as exc:
        command.error(str(exc))
    started = datetime.now(timezone.utc)
    clock = perf_counter()
    stages = set(STAGES if not args.stage or "all" in args.stage else args.stage)
    try:
        k = sorted({int(value) for value in args.cutoffs.split(",")})
        if not k or k[0] < 1:
            raise ValueError
    except ValueError:
        command.error("--cutoffs requires positive comma-separated integers")
    directory = args.output or Path("evaluation/runs") / started.strftime("%Y%m%dT%H%M%S%fZ")
    scoring_dataset = dataset_identity(release)
    if args.replay:
        approval = args.rebind.read_bytes() if args.rebind else None
        try:
            source, stages, raw, indexed, schema_version, source_hash = load_replay(
                args.replay.read_bytes(), corpus.identity, selected, stages if args.stage else None, release, approval)
            for name, digest in source.get("knowledge_files_sha256", {}).items():
                if name not in {"knowledge.sqlite3", "legal_references.jsonl", "legal_nodes.jsonl"}:
                    raise ValueError(f"Unknown replay knowledge snapshot file: {name}")
                if hash_file(corpus.path / name) != digest:
                    raise ValueError(f"Replay knowledge snapshot file SHA-256 mismatch: {name}")
            reviews = RunReviews.model_validate_json(args.reviews.read_bytes()) if args.reviews else None
            if reviews and (reviews.raw_run_sha256 != source_hash or not reviews.cases.keys() <= indexed.keys()):
                raise ValueError("Reviews must identify the exact source run and existing case IDs")
        except (OSError, ValueError) as exc:
            command.error(str(exc))
        manifest = source.copy()
        source_dataset = source.get("source_dataset") or {
            "dataset_version": source["dataset_version"], "dataset_sha256": source["dataset_sha256"],
        }
        manifest.update({"source_run_sha256": source_hash,
                         "origin_run_sha256": source.get("origin_run_sha256", source_hash),
                         "source_started_at_utc": source.get("source_started_at_utc", source["started_at_utc"]),
                         "reviews_sha256": hash_file(args.reviews) if reviews else None,
                         "gold_rebinding": json.loads(approval) if approval is not None else None,
                         "scoring_dependencies": versions(), "scoring_code_sha256": code_hashes()})
        directory.mkdir(parents=True, exist_ok=False)
    else:
        reviews = None
        source_dataset = scoring_dataset
        schema_version = 2
        retriever_config = load_retrieval_config(args.retrieval_config)
        profile = args.profile or ("stage10-c" if stages - {"retrieval"} and not args.retrieval_config else "configured")
        if profile == "stage10-c":
            retriever_config = stage10_c(retriever_config)
        experiment = tomllib.loads(args.config.read_text(encoding="utf-8")) if args.config else {}
        if experiment.keys() - {"agent"}:
            raise ValueError("Experiment TOML only accepts an [agent] table")
        agent_config = AgentConfig(**experiment.get("agent", {}))
        raw = []
        with ExitStack() as stack:
            retriever = stack.enter_context(Retriever(retriever_config))
            if retriever.corpus != corpus:
                raise ValueError("The active corpus changed during evaluation initialization")
            model = ChatModel.from_settings(args.provider) if stages - {"retrieval"} else None
            if model:
                stack.callback(model.close)
            agent = ReguLensAgent(retriever, model, config=agent_config,
                                  evidence=SnapshotEvidence(corpus.path)) if model else None
            manifest = provenance(retriever_config, corpus, agent_config, model, args.mode, stages, k)
            directory.mkdir(parents=True, exist_ok=False)
            manifest.update({"profile": profile, "stages": sorted(stages), "strategy": args.strategy, "split": args.split,
                             "started_at_utc": started.isoformat(), "dataset_version": release.dataset_version,
                             "dataset_sha256": release.sha256, "source_dataset": source_dataset})
            for case in selected:
                row = observe(case, stages, retriever, agent, args.strategy, k, args.mode, chunks, manifest["agent"])
                raw.append(row)
                write_json(directory / "observations.json", {"schema_version": schema_version, "complete": False,
                                                              "manifest": manifest, "cases": raw})
                print(case.question_id, row.get("agent", {}).get("status", "retrieval"), flush=True)
    manifest.update({"kind": "draft_capture" if args.capture_draft else "formal",
                     "source_dataset": source_dataset, "scoring_dataset": scoring_dataset,
                     "observations_schema_version": schema_version, "run_mode": "replay" if args.replay else "capture",
                     "stages": sorted(stages), "dataset_version": release.dataset_version,
                     "dataset_sha256": release.sha256, "split": args.split, "started_at_utc": started.isoformat(),
                     "CELEX": sorted({c.CELEX for c in selected}), "document_version": sorted({c.document_version for c in selected}),
                     "diagnostic": args.diagnostic, "question_ids": [c.question_id for c in selected],
                     "observation_usage": usage(raw)})
    write_json(directory / "observations.json", {"schema_version": schema_version, "complete": True,
                                                  "manifest": manifest, "cases": raw})
    write_json(directory / "review_schema.json", RunReviews.model_json_schema())
    manifest["observations_sha256"] = hash_file(directory / "observations.json")
    with ExitStack() as stack:
        judge = None
        judge_unavailable = None
        use_judge = bool(args.judge)
        manifest["judge_mode"] = "disabled" if not use_judge else "configured_if_available"
        if "generation" in stages and not args.capture_draft and use_judge:
            from .ragas_eval import RagasJudge
            try:
                judge = RagasJudge.from_env()
                if judge is None and args.judge:
                    judge_unavailable = {"error_type": "UnconfiguredJudgeProvider"}
            except (ImportError, ValueError) as exc:
                judge_unavailable = {"error_type": type(exc).__name__}
            if judge:
                stack.callback(judge.close)
        manifest["judge"] = judge.description(manifest.get("agent_model")) if judge else None
        manifest["judge_configuration_error"] = judge_unavailable
        evaluated = [evaluate(case, row, manifest, chunks,
                              reviews.cases.get(case.question_id) if reviews else None, judge)
                     for case, row in zip(selected, raw, strict=True)]
        flag_bilingual_gaps(evaluated, max(manifest["retrieval"]["cutoffs"]))
        manifest["judge_usage"] = judge.usage() if judge else None
    manifest["new_judge_llm_calls"] = judge.chat_calls if judge else 0
    manifest["finished_at_utc"] = datetime.now(timezone.utc).isoformat()
    manifest["elapsed_ms"] = (perf_counter() - clock) * 1000
    export(directory, manifest, raw, evaluated)
    print(f"Results in {directory}", flush=True)
    return int(bool(judge_unavailable) or any(row["errors"] or row.get("agent", {}).get("status") == "error"
                                              for row in raw))


if __name__ == "__main__":
    raise SystemExit(main())
