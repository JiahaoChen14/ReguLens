"""Run a Stage 04 A–E ablation against the existing frozen bilingual Gold mapping."""
import argparse
from dataclasses import asdict
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from statistics import mean
from time import perf_counter

from evaluate_external_benchmark import BILINGUAL, FIXTURES, HIT_FIELDS, freeze, read_json

ROOT = Path(__file__).resolve().parents[1]

from regulens.agent import AgentConfig, STRATEGIES, open_agent
from regulens.agent_schema import Understanding
from regulens.retrieval_data import hash_file, write_json
from regulens.retrieval_models import model_revision


def select_cases(questions, mappings, sample):
    groups = {kind: [] for kind in ("single_hop", "multi_hop", "unanswerable")}
    for case in questions:
        if mappings[case["question_id"]]["status"] in {"mapped", "diagnostic"}:
            groups[case["query_type"]].append(case)
    if sample == "full":
        return [case for group in groups.values() for case in group]
    quotas = {"single_hop": 2, "multi_hop": 2, "unanswerable": 1}
    excluded = ({case["question_id"] for case in select_cases(questions, mappings, "pilot")}
                if sample == "holdout" else set())
    seed = "regulens-stage04-pilot-v1/" if sample == "pilot" else "regulens-stage04-holdout-v1/"
    return [case for kind, group in groups.items()
            for case in sorted((c for c in group if c["question_id"] not in excluded),
                               key=lambda c: sha256((seed + c["question_id"]).encode()).hexdigest())[:quotas[kind]]]


def quality(rows, mapping):
    if mapping["status"] != "mapped":
        return None
    groups = [{row["chunk_id"] for row in ref["chunks"]} for ref in mapping["references"]]
    if not groups or not all(groups):
        raise ValueError("Mapped questions must have non-empty Gold evidence groups")
    result = {}
    for k in (1, 3, 5, 10):
        hits = {row["chunk_id"] for row in rows[:k]}
        satisfied = sum(group <= hits for group in groups)
        result.update({f"hit_rate@{k}": int(any(group & hits for group in groups)),
                       f"recall@{k}": satisfied / len(groups),
                       f"full_recall@{k}": int(satisfied == len(groups))})
    return result


def summary(runs):
    groups = {"overall": runs}
    for language in ("zh", "en"):
        groups[language] = [r for r in runs if r["language"] == language]
    for kind in ("single_hop", "multi_hop", "unanswerable"):
        groups[kind] = [r for r in runs if r["query_type"] == kind]
        for language in ("zh", "en"):
            groups[f"{kind}_{language}"] = [r for r in groups[kind] if r["language"] == language]
    result = {}
    for label, group in groups.items():
        scored = [row["quality"] for row in group if row["quality"] is not None]
        multihop = [row["quality"] for row in group if row["query_type"] == "multi_hop" and row["quality"] is not None]
        tokens = [row["token_usage"] for row in group if row["token_usage"]["reported_calls"]]
        result[label] = {
            "runs": len(group), "scored": len(scored), "errors": sum(row["status"] == "error" for row in group),
            "quality": {key: mean(row[key] for row in scored) for key in scored[0]} if scored else {},
            "multi_hop_full_recall": {f"full_recall@{k}": mean(row[f"full_recall@{k}"] for row in multihop)
                                      for k in (1, 3, 5, 10)} if multihop else {},
            "mean_retriever_calls": mean(row["retriever_calls"] for row in group) if group else None,
            "mean_llm_calls": mean(row["llm_calls"] for row in group) if group else None,
            "mean_latency_ms": mean(row["latency_ms"] for row in group) if group else None,
            "mean_reported_tokens": {key: mean(t[key] for t in tokens if t[key] is not None)
                                     if any(t[key] is not None for t in tokens) else None for key in ("input", "output")},
            "runs_with_reported_tokens": len(tokens),
        }
    return result


def run(agent, case, mapping, language, strategy):
    start = perf_counter()
    question = case[f"query_{language}"]
    state = agent.invoke(question, strategy=strategy, retrieval_only=True)
    rows = state["merged_chunks"]
    hits = [{**{key: row.get(key) for key in HIT_FIELDS}, "merged_rank": row["merged_rank"],
             "retrieval_sources": row["retrieval_sources"]} for row in rows]
    retrieved = [{"subquery_id": batch["subquery_id"], "round": batch["round"], "queries": batch["queries"],
                  "metrics": batch["metrics"], "hits": [{key: row.get(key) for key in HIT_FIELDS} for row in batch["hits"]]}
                 for batch in state["retrieved_chunks"]]
    return {
        "question_id": case["question_id"], "query_type": case["query_type"], "language": language,
        "question": question, "latency_ms": (perf_counter() - start) * 1000, "quality": quality(rows, mapping),
        "gold": [{"reference": ref["gold_ref"], "chunk_ids": [row["chunk_id"] for row in ref["chunks"]]}
                 for ref in mapping["references"]],
        "hits": hits, "retrieved": retrieved, "sub_queries": state["sub_queries"],
        "coverage": state["coverage_assessments"], "status": state["status"], "error": state.get("error"),
        "rewrites": state["rewrite_count"], "retriever_calls": state["retriever_calls"],
        "llm_calls": state["llm_calls"], "token_usage": state["token_usage"],
        "cross_references": [{**{key: value for key, value in edge.items() if key != "chunk"},
                              "target_chunk_id": edge["chunk"]["chunk_id"]} for edge in state["cross_reference_chunks"]],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", choices=("ollama", "openai_compatible"))
    parser.add_argument("--sample", choices=("pilot", "holdout", "full"), default="full")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Choose a new output file to preserve previous results")
    policy_file = FIXTURES / "protocol.json"
    question_file = BILINGUAL / "questions.json"
    gold_file = BILINGUAL / "gold_mapping.json"
    policy = read_json(policy_file)
    source = read_json(gold_file)
    mappings = {row["question_id"]: row for row in source["cases"]}
    questions = select_cases(read_json(question_file), mappings, args.sample)
    config = AgentConfig(top_k=policy["top_k"])
    report = {
        "started_at_utc": datetime.now(timezone.utc).isoformat(), "complete": False, "sample": args.sample,
        "sampling_protocol": ("SHA-256 of regulens-stage04-{pilot|holdout}-v1/ + ID; "
                              "2 single, 2 multi, 1 diagnostic; holdout excludes pilot IDs"),
        "case_ids": [row["question_id"] for row in questions],
        "input_sha256": {f.name: hash_file(f) for f in (policy_file, question_file, gold_file)},
        "versions": {p: version(p) for p in ("langgraph", "pydantic", "qdrant-client", "torch", "transformers")},
        "policy": policy, "agent_config": asdict(config), "runs": {key: [] for key in STRATEGIES},
        "prompt_sha256": {path.name: hash_file(path) for path in sorted((ROOT / "src/regulens/agent_prompts").glob("*.txt"))},
    }
    with open_agent(provider=args.provider, config=config) as agent:
        retriever = agent.retriever
        freeze(policy, retriever.config, retriever.corpus)
        if source["corpus"] != retriever.corpus.identity:
            raise ValueError("Gold mapping belongs to a different snapshot")
        for name, filename in (("embedding", "pytorch_model.bin"), ("reranker", "model.safetensors")):
            fingerprint = model_revision(getattr(retriever.config, name).path, filename)
            if policy[f"{name}_revision_sha256"] != fingerprint:
                raise ValueError(f"Local {name} checkpoint differs from frozen Stage 03.2 benchmark")
        report["model"] = {"provider": agent.model.provider, "name": agent.model.model,
                           "context": agent.model.context}
        if agent.model.provider == "ollama":
            base = agent.model.base_url.removesuffix("/api")
            tags = agent.model.client.get(base + "/api/tags")
            tags.raise_for_status()
            report["model"]["digest"] = next((entry["digest"] for entry in tags.json()["models"]
                                               if entry["name"] == agent.model.model), None)
        warmup = "AI risk management lifecycle"
        agent.invoke(warmup, retrieval_only=True, strategy="A")
        agent.model.complete("warmup", "Return short JSON.", {"question": warmup},
                             Understanding)
        report["warmup"] = warmup
        for index, question in enumerate(questions):
            for language in (("en", "zh") if index % 2 == 0 else ("zh", "en")):
                for offset in range(len(STRATEGIES)):
                    strategy = STRATEGIES[(index + offset) % len(STRATEGIES)]
                    result = run(agent, question, mappings[question["question_id"]], language, strategy)
                    report["runs"][strategy].append(result)
                    write_json(args.output, report)
                    print(question["question_id"], language, strategy, result["status"],
                          result["latency_ms"] // 1000, "s", flush=True)
    report["summary"] = {key: summary(rows) for key, rows in report["runs"].items()}
    report["failure_cases"] = {key: [{k: row[k] for k in ("question_id", "language", "status", "error", "quality", "coverage")}
                                    for row in rows if row["status"] == "error" or
                                    (row["quality"] is not None and not row["quality"]["full_recall@10"])]
                               for key, rows in report["runs"].items()}
    report["complete"] = True
    write_json(args.output, report)


if __name__ == "__main__":
    main()
