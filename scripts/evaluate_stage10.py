"""Replay frozen bilingual plans through the production Agent and compare the first retrieval."""
import argparse
from collections import Counter
from dataclasses import asdict, replace
import hashlib
import json
from pathlib import Path
from time import perf_counter

from evaluate_stage08 import FROZEN, QUESTIONS, STAGES, Retriever, emit, hash_file, key, lines, mapping, read, summary, write_json
from evaluate_stage09 import score_trace, tracks
from regulens.agent import AgentConfig, ReguLensAgent
from regulens.agent_model import ChatModel, ModelReply
from regulens.bm25 import index_path
from regulens.dual_retrieval import select_evidence
from regulens.retrieval_config import load_retrieval_config
from regulens.retrieval_models import model_revision
from regulens.structural_chunks import structural_index_config, token_count, tokenizer_at

ROOT = Path(__file__).resolve().parents[1]
STAGE09 = ROOT / "evaluation/runs/stage09/ab"
ARMS = ("legacy_agent", "bilingual_agent", "recovery_agent")


class PlannerReplay:
    """Replay the Stage 09 schema replies and retain actual Legacy Agent model calls."""

    def __init__(self, model, previous=None):
        self.model = model
        self.cache = {} if previous is None else {
            row["request_sha256"]: row for row in lines(previous)
        }
        self.responses = None

    def complete(self, stage, system, data, schema):
        if stage == "bilingual_targets":
            return ModelReply(next(self.responses, ""))
        request = json.dumps([stage, system, data, schema.model_json_schema()], ensure_ascii=False, sort_keys=True)
        digest = hashlib.sha256(request.encode()).hexdigest()
        if digest not in self.cache:
            if self.model is None:
                raise RuntimeError(f"Missing frozen reply for {stage} ({digest})")
            reply = self.model.complete(stage, system, data, schema)
            self.cache[digest] = dict(request_sha256=digest, stage=stage, data=data, reply=asdict(reply))
        return ModelReply(**self.cache[digest]["reply"])


def regression(output, frozen, provider, model_replay):
    historical = read(STAGE09 / "manifest.json")
    if hash_file(frozen) != historical["plans_sha256"]:
        raise ValueError("Stage 09 plans differ from the frozen responses")
    replay_rows = {key(row): row for row in lines(frozen)}
    questions = tracks()
    if set(replay_rows) != {key(row) for row in questions}:
        raise ValueError("Frozen plans and questions do not align")
    if any(replay_rows[key(row)]["question"] != row["question"] for row in questions):
        raise ValueError("Frozen question text differs")
    base = load_retrieval_config()
    common = replace(base, replay_snapshot=historical["atomic_index"]["data_version"],
                     structural=replace(base.structural, enabled=True, ce_query_mode="target_query"))
    if common.rrf_k != 60 or common.reranker.max_length != historical["reranker_max_length"]:
        raise ValueError("Stage 09 ranking configuration differs")
    model = None if model_replay else ChatModel.from_settings(provider)
    replay = PlannerReplay(model, model_replay)
    trace_file = output / "retrieval_traces.jsonl"
    try:
        with Retriever(common) as engine:
            indexes = dict(atomic_index=engine._dense.manifest, structural_index=engine._structural_dense.manifest,
                           atomic_bm25_sha256=hash_file(index_path(common, engine.corpus)),
                           structural_bm25_sha256=hash_file(index_path(structural_index_config(common),
                                                                        engine._structural_corpus)))
            revision = model_revision(common.reranker.path, "model.safetensors")
            if any(historical[name] != value for name, value in indexes.items()) or revision != historical["reranker_revision"]:
                raise ValueError("Expected the exact Stage 09 snapshot, indexes, and reranker")
            agent = ReguLensAgent(engine, replay, config=AgentConfig())
            tokenizer = tokenizer_at(common.embedding.path)
            counts = Counter()
            with trace_file.open("x", encoding="utf-8") as stream:
                for row in questions:
                    for method in ARMS:
                        config = replace(common, target_planner="legacy" if method == ARMS[0] else "bilingual",
                                         evidence_recovery=method == ARMS[2])
                        engine.config = config
                        replay.responses = iter(replay_rows[key(row)]["raw"])
                        start = perf_counter()
                        state = agent.invoke(row["question"], strategy="E", retrieval_only=True,
                                             stop_after_first_retrieval=True)
                        trace = next((b["metrics"] for b in state["retrieved_chunks"] if b["metrics"]), {})
                        selection = state.get("evidence_selection", {})
                        final = state["merged_chunks"]
                        body_tokens = sum(token_count(tokenizer, item["text"]) for item in final)
                        if len(final) > 10 or body_tokens > 4096 or len(trace.get("candidate", ())) > 100:
                            raise ValueError(f"Agent exceeded the pinned budgets: {key(row)} {method}")
                        if selection and body_tokens != selection["body_tokens"]:
                            raise ValueError(f"Inconsistent selection token count: {key(row)} {method}")
                        counts[method] += bool(state["retrieval_round"])
                        planning = [n for n in state["execution_trace"] if n["node"] in ("understand", "decompose", "expand")]
                        emit(stream, dict(
                            **row, method=method, status=state["status"], error=state.get("error"),
                            plan=next((n["sub_queries"] for n in planning if n["node"] == "decompose"
                                       and "sub_queries" in n), []),
                            planning=planning, selection=selection, final=final,
                            body_tokens=body_tokens, candidate=trace.get("candidate", []),
                            ranking=trace.get("ranking", []), target_rankings=trace.get("target_rankings", {}),
                            index_rankings=trace.get("index_rankings", {}), channel_queries=trace.get("channel_queries", {}),
                            target_requests=trace.get("target_requests", {}), ce_scope=trace.get("ce_scope"),
                        ))
                        print(method, *key(row), len(final), round(perf_counter() - start, 2), flush=True)
            with (output / "agent_model_replies.jsonl").open("x", encoding="utf-8") as stream:
                for reply in replay.cache.values():
                    emit(stream, reply)
            evaluate(output, engine, historical)
            write_json(output / "manifest.json", dict(
                agent_entry="ReguLensAgent.invoke E retrieval_only via first retrieve",
                legacy_model=model.model if model else None, legacy_model_replay=bool(model_replay),
                agent_replies_sha256=hash_file(output / "agent_model_replies.jsonl"),
                questions_sha256=hash_file(QUESTIONS), bilingual_plans_sha256=hash_file(frozen),
                frozen_cases_sha256=historical["frozen_cases_sha256"],
                **indexes, reranker_revision=revision, candidate_k=100, ce_k=20, final_k=10, body_tokens=4096,
                rrf_k=60, retrieval_completed=dict(counts), agent_config=asdict(agent.config),
            ))
    finally:
        if model:
            model.close()


def evaluate(output, engine, historical):
    if hash_file(FROZEN) != historical["frozen_cases_sha256"]:
        raise ValueError("Evaluation labels differ from Stage 09")
    labels = {key(case): case for case in read(FROZEN) if case["query_type"] == "multi_hop"}
    gold = {cid for case in labels.values() for ids in case["gold_groups"].values() for cid in ids}
    spans, sizes = mapping(engine, gold)
    results = {method: {} for method in ARMS}
    with (output / "cases.jsonl").open("x", encoding="utf-8") as stream:
        for trace in lines(output / "retrieval_traces.jsonl"):
            label = labels[key(trace)]
            if label["question"] != trace["question"]:
                raise ValueError(f"Frozen question text differs: {key(trace)}")
            result = score_trace(trace, label["gold_groups"], spans, sizes)
            result["selection"] = trace["selection"]
            results[trace["method"]][key(trace)] = result
            emit(stream, result)
    comparisons = {}
    recovery = results[ARMS[-1]]
    for method in ARMS[:-1]:
        comparisons[method] = {}
        for stage in STAGES:
            stages = {"gains": [], "losses": []}
            for track, row in recovery.items():
                old = results[method][track]["metrics"][stage]["full_recall"]
                new = row["metrics"][stage]["full_recall"]
                if old != new:
                    stages["gains" if new else "losses"].append(track)
            comparisons[method][stage] = stages
    write_json(output / "summary.json", dict(tracks=len(labels), unique_gold=len(gold),
               **{name: summary(results[name].values()) for name in ARMS}, recovery_changes=comparisons))


FOCUS = {("m01", "zh"), ("m06", "en"), ("m06", "zh"), ("m11", "en"), ("m11", "zh"),
         ("a11", "zh"), ("x74", "zh"), ("x76", "zh")}


def write_diagnostics(output):
    historical = read(STAGE09 / "manifest.json")
    catalog = read(ROOT / "evaluation/runs/stage08/measured/structural_coordinates.json")
    layout = {cid: row["atomic_chunk_ids"] for cid, row in catalog.items()}
    gold = read(ROOT / "evaluation/runs/external_rag_benchmark/reproduction/evidence_mapping.json")["gold"]
    tokenizer = tokenizer_at(load_retrieval_config().embedding.path)
    comparisons = ((STAGE09, "historical_retriever"), (output, "agent"))
    spans = {cid: {cid: [(0, 1)]} for cid in gold}
    spans.update({cid: {atom: [(0, 1)] for atom in atoms if atom in gold}
                  for cid, atoms in layout.items() if any(atom in gold for atom in atoms)})
    sizes = dict.fromkeys(gold, 1)
    prefixes = []

    def covers(row, cid):
        chunk_id = row["chunk_id"]
        return cid in layout.get(chunk_id, (chunk_id,))

    with (output / "focus_diagnostics.jsonl").open("x", encoding="utf-8") as stream:
        for directory, entry in comparisons:
            cases = {(*key(row), row["method"]): row for row in lines(directory / "cases.jsonl")}
            for trace in lines(directory / "retrieval_traces.jsonl"):
                method = trace["method"]
                case = cases[*key(trace), method]
                prefix_ranks = None
                if method == ARMS[-1]:
                    prefix_meta = {}
                    selected, _ = select_evidence(trace["ranking"], tokenizer, historical["final_k"],
                                                  metrics=prefix_meta)
                    prefix = score_trace(dict(trace, final=selected), case["gold_groups"], spans, sizes)
                    prefix_ranks = prefix["gold_ranks"]["final"]
                    prefixes.append(dict(question_id=trace["question_id"], language=trace["language"],
                                         prefix=prefix["metrics"]["final"], coverage=case["metrics"]["final"],
                                         gold_ranks=prefix_ranks, selection=prefix_meta))
                if key(trace) not in FOCUS:
                    continue
                selection = trace.get("selection", {})
                if entry == "historical_retriever":
                    selected, _ = select_evidence(trace["ranking"], tokenizer, historical["final_k"],
                                                  metrics=selection)
                    if [row["chunk_id"] for row in selected] != [row["chunk_id"] for row in trace["final"]]:
                        raise ValueError("Could not reproduce Stage 09 prefix selection")
                per_evidence = {}
                for cid, failure in case["first_missing"].items():
                    row = gold[cid]
                    channels = {
                        goal: {
                            index: [dict(chunk_id=hit["chunk_id"], dense=hit["dense_rank"],
                                         bm25=hit["bm25_rank"], rrf=hit["rrf_rank"])
                                    for hit in results if covers(hit, cid)]
                            for index, results in indexes.items()
                        }
                        for goal, indexes in trace["index_rankings"].items()
                    }
                    per_evidence[cid] = dict(
                        structure_path=row["structure_path"], article=row["article"], phase=failure,
                        channels=channels,
                        candidate=case["gold_ranks"]["candidate"][cid],
                        local_ce={qid: ranks[cid] for qid, ranks in case["target_ce_ranks"].items()},
                        merged_ce=case["full_ce_ranks"][cid], final=case["gold_ranks"]["final"][cid],
                        final_with_prefix_on_same_ce=prefix_ranks[cid] if prefix_ranks is not None else None,
                    )
                emit(stream, dict(question_id=trace["question_id"], language=trace["language"],
                                  method=method, entry=entry, question=trace["question"],
                                  plan=trace.get("plan", list(trace["target_requests"].values())),
                                  agent_planning=trace.get("planning", []),
                                  channel_queries=trace["channel_queries"],
                                  target_queries={qid: row["query"] for qid, row in trace["target_rankings"].items()},
                                  ce_scope=trace["ce_scope"], selection=selection, gold=per_evidence))
    write_json(output / "selection_replay.json", prefixes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--plans", type=Path, default=STAGE09 / "plans.jsonl")
    parser.add_argument("--provider", default="ollama", choices=("ollama", "openai_compatible"))
    parser.add_argument("--model-replay", type=Path)
    parser.add_argument("--diagnostics-only", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if not args.diagnostics_only:
        regression(args.output, args.plans, args.provider, args.model_replay)
    write_diagnostics(args.output)
