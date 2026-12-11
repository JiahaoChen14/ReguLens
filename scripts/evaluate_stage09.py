"""Capture question-only plans and compare Stage 08 and bilingual retrieval."""
import argparse
from dataclasses import replace
import hashlib
from pathlib import Path
from time import perf_counter

from evaluate_stage08 import (
    FROZEN, QUESTIONS, STAGES, STAGE07, Retriever, emit, hash_file, key, lines,
    load_retrieval_config, mapping, model_revision, read, scores, summary, write_json,
)
from regulens.agent_model import ChatModel
from regulens.bm25 import index_path
from regulens.retrieval_targets import (
    TARGET_RETRY, TargetPlan, complete_grounded_targets, target_request, validate_plan,
)

import httpx

MEASURED = FROZEN.parents[2] / "stage08/measured"


def prompts():
    path = QUESTIONS.parents[3] / "src/regulens/agent_prompts"
    return "\n".join((path / name).read_text(encoding="utf-8").strip()
                     for name in ("system.txt", "bilingual_targets.txt"))


def tracks():
    questions = read(QUESTIONS)
    if hash_file(QUESTIONS) != read(MEASURED / "manifest.json")["questions_sha256"]:
        raise ValueError("Frozen Stage 08 questions have changed")
    if len(questions) != 13 or any(set(languages) != {"en", "zh"} for languages in questions.values()):
        raise ValueError("Expected 13 bilingual questions")
    return [dict(question_id=qid, language=lang, question=question)
            for qid, languages in questions.items() for lang, question in languages.items()]


def capture(output, provider):
    model = ChatModel.from_settings(provider)
    system = prompts()
    try:
        with (output / "plans.jsonl").open("x", encoding="utf-8") as stream:
            for row in tracks():
                data = dict(original_question=row["question"], original_language=row["language"])
                raw, issues = [], []
                targets = []
                for attempt in range(2):
                    try:
                        prompt = system
                        if attempt:
                            prompt += TARGET_RETRY
                        reply = model.complete("bilingual_targets", prompt, data, TargetPlan)
                        raw.append(reply.content)
                        plan = TargetPlan.model_validate_json(reply.content)
                        targets = validate_plan(row["question"], row["language"], plan)
                        break
                    except (ValueError, httpx.HTTPError, KeyError, TypeError, IndexError) as exc:
                        issues.append(type(exc).__name__)
                        if isinstance(exc, httpx.HTTPError):
                            break
                emit(stream, dict(**row, targets=[target.model_dump() for target in targets],
                                  raw=raw, issues=issues))
                print("plan", *key(row), len(targets), flush=True)
    finally:
        model.close()
    write_json(output / "planner.json", dict(
        provider=model.provider, model=model.model, questions_sha256=hash_file(QUESTIONS),
        system_sha256=hashlib.sha256(system.encode()).hexdigest(),
        plans_sha256=hash_file(output / "plans.jsonl"),
    ))


def score_trace(trace, groups, spans, sizes):
    required = {cid for ids in groups.values() for cid in ids}

    def score(rows, k):
        return scores([(row["chunk_id"], None) for row in rows[:k]], required, spans, sizes, max(k, 1))

    stages = dict(candidate=trace["candidate"], reranker=trace["ranking"], final=trace["final"])
    metrics, ranks = {}, {}
    for stage, (k, _) in STAGES.items():
        metrics[stage], ranks[stage] = score(stages[stage], k)
    return dict(
        question_id=trace["question_id"], language=trace["language"], method=trace["method"],
        gold_groups=groups, metrics=metrics, gold_ranks=ranks,
        full_ce_ranks=score(trace["ranking"], len(trace["ranking"]))[1],
        target_ce_ranks={name: score(item["ranking"], len(item["ranking"]))[1]
                         for name, item in trace["target_rankings"].items()},
        first_missing={cid: next((label for stage, (_, label) in STAGES.items()
                                  if ranks[stage][cid] is None), None) for cid in sorted(required)},
        body_tokens=trace["body_tokens"],
    )


def compare(output, plan_file):
    inputs = tracks()
    captured = {key(row): row for row in lines(plan_file)}
    if set(captured) != {key(row) for row in inputs}:
        raise ValueError("Captured plans must cover exactly the frozen tracks")
    plans = {}
    for row in inputs:
        capture_row = captured[key(row)]
        if capture_row["question"] != row["question"]:
            raise ValueError(f"Captured question differs: {key(row)}")
        question, language = row["question"], row["language"]
        plans[key(row)] = (complete_grounded_targets(
            question, language, validate_plan(question, language, TargetPlan(targets=capture_row["targets"])),
        ) if capture_row["targets"] else [])

    config = load_retrieval_config()
    if config.rrf_k != 60:
        raise ValueError("Both arms require Stage 08 RRF k=60")
    config = replace(config, target_planner="bilingual",
                     structural=replace(config.structural, enabled=True, ce_query_mode="target_query"))
    trace_file = output / "retrieval_traces.jsonl"
    with Retriever(config) as engine:
        revision = model_revision(config.reranker.path, "model.safetensors")
        historical = read(MEASURED / "manifest.json")
        for name, index in (("atomic_index", engine._dense), ("structural_index", engine._structural_dense)):
            for field in ("data_version", "data_sha256", "embedding", "chunk_count"):
                if index.manifest[field] != historical[name][field]:
                    raise ValueError(f"{name} {field} differs from Stage 08")
        if revision != historical["reranker_revision"]:
            raise ValueError("Reranker differs from Stage 08")
        with trace_file.open("x", encoding="utf-8") as stream:
            for row in inputs:
                question = row["question"]
                for method in ("stage08", "bilingual"):
                    trace = {}
                    start = perf_counter()
                    if method == "stage08":
                        final = engine.retrieve(question, top_k=10, metrics=trace)
                        trace.pop("query")
                    else:
                        targets = {t.target_id: target_request(t) for t in plans[key(row)]}
                        final = engine.retrieve_objectives(question, targets, top_k=10, metrics=trace)
                    emit(stream, dict(**row, method=method, final=final, **trace))
                    print(method, *key(row), round(perf_counter() - start, 2), flush=True)

        # The question/plan handoff and all retrieval finish before loading evidence labels.
        if hash_file(FROZEN) != historical["frozen_cases_sha256"]:
            raise ValueError("Gold cases differ from the frozen Stage 08 labels")
        gold_cases = {key(case): case for case in read(FROZEN) if case["query_type"] == "multi_hop"}
        gold = {cid for case in gold_cases.values() for ids in case["gold_groups"].values() for cid in ids}
        if set(gold_cases) != set(plans) or len(gold) != 21:
            raise ValueError("Unexpected frozen tracks or evidence IDs")
        spans, sizes = mapping(engine, gold)
        outcomes = {"stage08": {}, "bilingual": {}}
        with (output / "cases.jsonl").open("x", encoding="utf-8") as stream:
            for trace in lines(trace_file):
                case = gold_cases[key(trace)]
                if case["question"] != trace["question"]:
                    raise ValueError(f"Frozen question text differs: {key(trace)}")
                result = score_trace(trace, case["gold_groups"], spans, sizes)
                outcomes[trace["method"]][key(trace)] = result
                emit(stream, result)
        base = outcomes["stage08"]
        new = outcomes["bilingual"]
        history = {key(row): row for row in lines(MEASURED / "cases.jsonl")}
        deltas = {}
        for stage in STAGES:
            deltas[stage] = dict(gains=[], losses=[])
            for track in base:
                before = base[track]["metrics"][stage]["full_recall"]
                after = new[track]["metrics"][stage]["full_recall"]
                if before != after:
                    deltas[stage]["gains" if after else "losses"].append(track)
        write_json(output / "summary.json", dict(
            tracks=len(base), unique_gold=len(gold),
            stage08=summary(base.values()), bilingual=summary(new.values()), full_recall_changes=deltas,
            stage08_rank_agreement=sum(
                all(base[track][f] == history[track][f]
                    for f in ("metrics", "gold_ranks", "full_ce_ranks", "target_ce_ranks")) for track in base),
        ))
        write_json(output / "manifest.json", dict(
            questions_sha256=hash_file(QUESTIONS), plans_sha256=hash_file(plan_file),
            frozen_cases_sha256=hash_file(FROZEN),
            scorer_sha256=hash_file(STAGE07 / "reproduction/assemble.py"),
            atomic_index=engine._dense.manifest, structural_index=engine._structural_dense.manifest,
            atomic_bm25_sha256=hash_file(index_path(config, engine.corpus)),
            structural_bm25_sha256=hash_file(index_path(engine._structural_dense.config, engine._structural_corpus)),
            reranker_revision=revision, reranker_max_length=config.reranker.max_length,
            candidate_k=100, ce_k=20, final_k=10, body_tokens=4096, rrf_k=config.rrf_k,
            ce_query_mode=config.structural.ce_query_mode, stage08_cases_sha256=hash_file(MEASURED / "cases.jsonl"),
        ))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--provider", choices=("ollama", "openai_compatible"), help="Capture question-only plans")
    modes.add_argument("--plans", type=Path, help="Compare retrieval using previously captured plans")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    if args.plans:
        compare(args.output, args.plans)
    else:
        capture(args.output, args.provider)
