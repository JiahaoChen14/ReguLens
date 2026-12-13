"""Full Agent capture, then export for evaluation by Codex or a configured LLM."""
import argparse
import tomllib
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path

import httpx

from regulens.agent import AgentConfig, ReguLensAgent
from regulens.agent_model import ChatModel, DEEPSEEK_OPTIONS, DEEPSEEK_URL, MODEL, OLLAMA, connection
from regulens.agent_retrieval import SnapshotEvidence
from regulens.config import env_values
from regulens.workflow import WORKFLOWS, PROFILES
from regulens.retrieval import MODES, Retriever
from regulens.retrieval_config import load_retrieval_config
from regulens.retrieval_data import Corpus, hash_file, write_json
from .benchmark import RELEASE, load_cases
from .run import observe, stage10_c
from .settings import case_digest, provenance

ROOT = Path(__file__).resolve().parents[1]
STAGES = {"generation", "citation", "refusal", "coverage"}
MODEL_OPTIONS = {"temperature": 0, "seed": 42, "think": False, "num_predict": 2048}


def deepseek_key():
    return os.getenv("DEEPSEEK_API_KEY", "").strip() or env_values(ROOT / ".env").get("DEEPSEEK_API_KEY", "")


def local_models(client, requested=None):
    tags = client.get("/api/tags").raise_for_status().json()["models"]
    for tag in tags:
        name = tag["name"]
        if tag.get("remote_host") or (requested is not None and name != requested):
            continue
        info = client.post("/api/show", json={"model": name}).raise_for_status().json()
        if "completion" in info.get("capabilities", []) and not info.get("remote_host"):
            yield tag


def installed(model_name=MODEL, endpoint=OLLAMA):
    with httpx.Client(base_url=endpoint.removesuffix("/api"), trust_env=False, timeout=15) as client:
        models = {tag["name"]: tag["digest"] for tag in local_models(client, model_name)}
        if model_name not in models:
            raise ValueError("A local Ollama completion model is required")
        return {"version": client.get("/api/version").raise_for_status().json()["version"], "models": models}


class ObservedModel(ChatModel):
    """Save actual coverage inputs for offline workflow diagnostics only."""

    def complete(self, stage, system, data, schema):
        if stage == "coverage":
            self.checkpoints.append(data)
        try:
            return super().complete(stage, system, data, schema)
        except httpx.HTTPStatusError as exc:
            if self.provider != "ollama" and exc.response.status_code in (400, 401, 402, 403, 404, 422):
                self.fatal_status = exc.response.status_code
            raise


def select(cases, split, ids, *, exploratory=False):
    if ids and split != "dev" and not exploratory:
        raise ValueError("Test is only run as a complete frozen split")
    selected = [q for q in cases if q.split == split and (not ids or q.question_id in ids)]
    if not selected or (ids and len(selected) != len(ids)):
        raise ValueError("Unknown, duplicate or ineligible IDs")
    return selected


def setup_model(provider, model_name, endpoint):
    credentials = connection(provider, model_name, endpoint)
    kind, url, name, _ = credentials
    if kind == "deepseek" and not credentials[-1]:
        credentials = (kind, url, name, deepseek_key())
    service = installed(name, url) if kind == "ollama" else None
    return credentials, service


def record_model(manifest, service, provider, name):
    if service:
        manifest["ollama"] = service
        manifest["agent_model"]["model_digest"] = service["models"][name]
        manifest["model_options"] = MODEL_OPTIONS
    else:
        manifest["agent_model"].update(context=None, schema_mode="system_prompt")
        manifest["model_options"] = (DEEPSEEK_OPTIONS if provider == "deepseek" else
                                     {"temperature": 0, "response_format": {"type": "json_object"}})


def capture(folder, cases, corpus, chunks, *, model_name=None, config=None, on_result=None, deepseek=None,
            provider="ollama", endpoint=None, exploratory=False, profile="bilingual-recovery",
            strategy="cross-reference", mode="hybrid_rerank", budget=None):
    if not cases or any(q.split != cases[0].split for q in cases):
        raise ValueError("One nonempty split required")
    if cases[0].split == "test":
        frozen = load_cases(chunks)
        ids = [q.question_id for q in cases] if exploratory else []
        if cases != select(frozen, "test", ids, exploratory=exploratory):
            raise ValueError("Test requires the complete frozen split unless exploratory")
    config = config or load_retrieval_config()
    if profile in ("stage10-c", "bilingual-recovery"):
        config = stage10_c(config)
        profile = "bilingual-recovery"
    elif profile != "configured":
        raise ValueError("Unknown retrieval profile")
    validate_mode(config, mode)
    budget = budget or AgentConfig()
    if deepseek:
        provider, model_name = "deepseek", deepseek
    credentials, service = setup_model(provider, model_name, endpoint)
    strategy = workflow_name(strategy)
    with closing(ObservedModel(*credentials)) as model, Retriever(config) as retriever:
        if retriever.corpus != corpus:
            raise ValueError("Active snapshot changed")
        retriever.validate_indexes()
        manifest = provenance(config, corpus, budget, model, mode, STAGES, [10])
        manifest.update(profile=profile, strategy=strategy, split=cases[0].split,
                        run_mode="exploratory" if exploratory else ("formal" if cases[0].split == "test" else "dev"),
                        dataset_version=RELEASE.stem,
                        dataset_sha256=hash_file(RELEASE), question_ids=[q.question_id for q in cases],
                        started_at=datetime.now(timezone.utc).isoformat(),
                        observations={})
        record_model(manifest, service, provider, credentials[2])
        agent = ReguLensAgent(retriever, model, config=budget, retrieval_mode=mode, evidence=SnapshotEvidence(corpus.path))
        folder.mkdir(parents=True, exist_ok=False)
        write_json(folder / "manifest.json", manifest)
        for index, case in enumerate(cases, 1):
            model.checkpoints = []
            row = observe(case, STAGES, retriever, agent, WORKFLOWS[strategy], [10], mode, chunks, manifest["agent"])
            row["coverage_inputs"] = model.checkpoints
            path = folder / "observations" / (case.question_id + ".json")
            write_json(path, row)
            manifest["observations"][case.question_id] = hash_file(path)
            write_json(folder / "manifest.json", manifest)
            if provider != "ollama" and getattr(model, "fatal_status", None):
                raise SystemExit(f"{provider} HTTP {model.fatal_status} at {case.question_id}. Stopped. Run: {folder}")
            print(index, "/", len(cases), case.question_id, row.get("agent", {}).get("status", row["errors"]), flush=True)
            if on_result:
                on_result(row)
        manifest["finished_at"] = datetime.now(timezone.utc).isoformat()
        write_json(folder / "manifest.json", manifest)


def read_case(folder, manifest, case):
    path = folder / "observations" / (case.question_id + ".json")
    if hash_file(path) != manifest["observations"][case.question_id]:
        raise ValueError(f"Observation digest mismatch for {case.question_id}")
    row = json.loads(path.read_bytes())
    if (row["question_id"] != case.question_id or row["case_sha256"] != case_digest(case)
            or row["expected"] != case.model_dump(mode="json")):
        raise ValueError("Wrong benchmark case")
    return row


def validate_mode(config, mode):
    if mode not in MODES or (mode != "hybrid_rerank" and
                             (config.structural.enabled or config.target_planner == "bilingual")):
        raise ValueError("Dual retrieval requires hybrid_rerank. Use configured with atomic legacy planning for ablation.")


def workflow_name(value):
    for name, code in WORKFLOWS.items():
        if value in (name, code):
            return name
    raise ValueError("Unknown workflow")


def options(parser):
    parser.add_argument("--provider", choices=("ollama", "deepseek", "openai_compatible"), default="ollama")
    parser.add_argument("--model")
    parser.add_argument("--endpoint")
    parser.add_argument("--profile", choices=(*PROFILES, "stage10-c"), default=PROFILES[0])
    parser.add_argument("--strategy", type=workflow_name, default="cross-reference")
    parser.add_argument("--mode", choices=MODES, default="hybrid_rerank")
    parser.add_argument("--retrieval-config", type=Path)
    parser.add_argument("--config", type=Path, help="TOML with [agent] budget overrides")


def experiment(args):
    params = tomllib.loads(args.config.read_text(encoding="utf8")) if args.config else {}
    if set(params) - {"agent"} or not isinstance(params.get("agent", {}), dict):
        raise ValueError("Experiment TOML expects an [agent] table")
    try:
        budget = AgentConfig(**params.get("agent", {}))
    except TypeError as exc:
        raise ValueError("Unknown Agent budget option") from exc
    return dict(provider=args.provider, endpoint=args.endpoint, profile=args.profile, strategy=args.strategy,
                mode=args.mode, budget=budget,
                config=load_retrieval_config(args.retrieval_config))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    options(parser)
    parser.add_argument("--split", choices=("dev", "test"), default="dev")
    parser.add_argument("--id", action="append", default=[])
    parser.add_argument("--exploratory", action="store_true")
    parser.add_argument("--deepseek", help="Compatibility alias for --provider deepseek --model NAME")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--replay", type=Path, help="Offline report from frozen observations and Judge outputs")
    mode.add_argument("--prepare", type=Path, help="Export existing observations for Codex without inference")
    mode.add_argument("--capture-only", action="store_true")
    mode.add_argument("--legacy-replay", dest="archive", type=Path, help=argparse.SUPPRESS)
    mode.add_argument("--evaluate", type=Path, help="Prepare Codex tasks or run an LLM reviewer")
    parser.add_argument("--reviewer", choices=("codex", "llm"), default="codex",
                        help="Reviewer for --evaluate or --replay")
    args = parser.parse_args(argv)
    folder = args.replay or args.prepare or args.archive or args.evaluate
    if args.reviewer == "llm" and not (args.evaluate or args.replay):
        parser.error("Use evaluate RUN --reviewer llm or replay RUN --reviewer llm")
    if args.deepseek and (args.model or args.endpoint or args.provider != "ollama"):
        parser.error("Use --deepseek alone or --provider deepseek --model NAME")
    if args.deepseek and folder:
        parser.error("--deepseek is only available for new runs")
    if args.exploratory and args.split != "test":
        parser.error("--exploratory requires --split test")
    if folder and (args.id or args.split != "dev"):
        parser.error("Replay takes its question list and split from the run")
    if folder:
        manifest = json.loads((folder / "manifest.json").read_bytes())
        corpus = Corpus.pinned(manifest["knowledge_snapshot"]["data_version"])
    else:
        corpus = Corpus.active()
    chunks = {c["chunk_id"]: c for c in corpus.chunks()}
    cases = load_cases(chunks)
    if not folder:
        group = "exploratory" if args.exploratory else ("pilot" if args.id else args.split)
        folder = ROOT / "experiments/runs" / group / ("baseline_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
        print("Run:", folder, flush=True)
        selected = select(cases, args.split, args.id, exploratory=args.exploratory)
        capture(folder, selected, corpus, chunks, deepseek=args.deepseek, exploratory=args.exploratory,
                model_name=args.model, **experiment(args))
        if args.capture_only:
            return 0
    invoke = bool(args.evaluate and args.reviewer == "llm")
    return report(folder, corpus, chunks, cases, prepare=not (args.replay or args.archive or invoke),
                  archive=bool(args.archive), reviewer=args.reviewer, invoke=invoke)


def report(folder, corpus, chunks, cases, *, prepare, archive=False, reviewer="codex", invoke=False):
    manifest = json.loads((folder / "manifest.json").read_bytes())
    exploratory = manifest.get("run_mode") == "exploratory"
    ids = manifest["question_ids"] if exploratory or manifest["split"] == "dev" else []
    selected = select(cases, manifest["split"], ids, exploratory=exploratory)
    if (not manifest.get("finished_at") or manifest["dataset_sha256"] != hash_file(RELEASE)
            or manifest["knowledge_snapshot"] != corpus.identity
            or manifest["question_ids"] != [q.question_id for q in selected]
            or any(hash_file(corpus.path / name) != digest
                   for name, digest in manifest["knowledge_files_sha256"].items())):
        raise ValueError("Incomplete or mismatched capture")
    from .baseline_score import score_run
    rows = [(case, read_case(folder, manifest, case)) for case in selected]
    return score_run(folder, rows, chunks, manifest, prepare=prepare, archive=archive,
                     reviewer=reviewer, invoke=invoke)


if __name__ == "__main__":
    raise SystemExit(main())
