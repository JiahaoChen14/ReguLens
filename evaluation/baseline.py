"""Full Stage 10 C / E capture, then export for offline Codex evaluation."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from regulens.agent import AgentConfig, ReguLensAgent
from regulens.agent_model import ChatModel, DEEPSEEK_OPTIONS, DEEPSEEK_URL
from regulens.agent_retrieval import SnapshotEvidence
from regulens.retrieval import Retriever
from regulens.retrieval_config import load_retrieval_config
from regulens.retrieval_data import Corpus, hash_file, write_json
from .benchmark import RELEASE, load_cases
from .run import observe, stage10_c
from .settings import case_digest, provenance

OLLAMA = "http://127.0.0.1:11434"
MODEL = "qwen3.5:9b-q4_K_M"
DEEPSEEK_MODELS = ("deepseek-v4-pro", "deepseek-flash")
STAGES = {"generation", "citation", "refusal", "coverage"}
MODEL_OPTIONS = {"temperature": 0, "seed": 42, "think": False, "num_predict": 2048}


def deepseek_key():
    key = os.getenv("DEEPSEEK_API_KEY", "").strip()
    if key:
        return key
    for name in (".env", ".env.example"):
        path = ROOT / name
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            field, _, value = line.partition("=")
            if field.strip() == "DEEPSEEK_API_KEY":
                key = value.strip().strip('"').strip("'").strip()
                if key:
                    return key
    return ""


def installed(model_name=MODEL):
    with httpx.Client(base_url=OLLAMA, trust_env=False, timeout=15) as client:
        tags = client.get("/api/tags").raise_for_status().json()["models"]
        models = {m["name"]: m["digest"] for m in tags}
        if model_name not in models:
            raise ValueError(f"Ollama model missing: {model_name}")
        return {"version": client.get("/api/version").raise_for_status().json()["version"],
                "models": {model_name: models[model_name]}}


class ObservedModel(ChatModel):
    """Save actual coverage inputs for offline workflow diagnostics only."""

    def complete(self, stage, system, data, schema):
        if stage == "coverage":
            self.checkpoints.append(data)
        try:
            return super().complete(stage, system, data, schema)
        except httpx.HTTPStatusError as exc:
            if self.provider == "deepseek" and exc.response.status_code in (400, 401, 402, 403, 404, 422):
                self.fatal_status = exc.response.status_code
            raise


def select(cases, split, ids):
    if ids and split != "dev":
        raise ValueError("Test is only run as a complete frozen split")
    selected = [q for q in cases if q.split == split and (not ids or q.question_id in ids)]
    if not selected or (ids and len(selected) != len(ids)):
        raise ValueError("Unknown, duplicate or ineligible IDs")
    return selected


def capture(folder, cases, corpus, chunks, *, model_name=MODEL, config=None, on_result=None, deepseek=None):
    preflight = config is not None or model_name != MODEL or bool(deepseek)
    if preflight and any(case.split != "dev" for case in cases):
        raise ValueError("Custom configurations are Dev only")
    config = stage10_c(config or load_retrieval_config())
    budget = AgentConfig()
    if deepseek:
        if deepseek not in DEEPSEEK_MODELS:
            raise ValueError("Unknown DeepSeek model")
        credentials = ("deepseek", DEEPSEEK_URL, deepseek, deepseek_key())
    else:
        service = installed(model_name)
        credentials = ("ollama", OLLAMA, model_name, None)
    with closing(ObservedModel(*credentials)) as model, Retriever(config) as retriever:
        if retriever.corpus != corpus:
            raise ValueError("Active snapshot changed")
        if preflight:
            retriever.validate_indexes()
        manifest = provenance(config, corpus, budget, model, "hybrid_rerank", STAGES, [10])
        manifest.update(profile="stage10-c", strategy="E", split=cases[0].split,
                        dataset_sha256=hash_file(RELEASE), question_ids=[q.question_id for q in cases],
                        started_at=datetime.now(timezone.utc).isoformat(), model_options=MODEL_OPTIONS,
                        observations={})
        if deepseek:
            manifest["model_options"] = DEEPSEEK_OPTIONS
            manifest["agent_model"].update(context=None, model_digest=None, model_version=None,
                                           model_family="DeepSeek", schema_mode="system_prompt")
        else:
            manifest["ollama"] = service
            manifest["agent_model"]["model_digest"] = service["models"][model_name]
        agent = ReguLensAgent(retriever, model, config=budget, evidence=SnapshotEvidence(corpus.path))
        folder.mkdir(parents=True, exist_ok=False)
        write_json(folder / "manifest.json", manifest)
        for index, case in enumerate(cases, 1):
            model.checkpoints = []
            row = observe(case, STAGES, retriever, agent, "E", [10], "hybrid_rerank", chunks, manifest["agent"])
            row["coverage_inputs"] = model.checkpoints
            path = folder / "observations" / (case.question_id + ".json")
            write_json(path, row)
            manifest["observations"][case.question_id] = hash_file(path)
            write_json(folder / "manifest.json", manifest)
            if deepseek and getattr(model, "fatal_status", None):
                raise SystemExit(f"DeepSeek HTTP {model.fatal_status} at {case.question_id}. Stopped. Run: {folder}")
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("dev", "test"), default="dev")
    parser.add_argument("--id", action="append", default=[])
    parser.add_argument("--deepseek", choices=DEEPSEEK_MODELS, help="Dev Agent via DeepSeek API (DEEPSEEK_API_KEY)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--replay", type=Path, help="Offline report from frozen observations and Judge outputs")
    mode.add_argument("--prepare", type=Path, help="Export existing observations for Codex without inference")
    mode.add_argument("--capture-only", action="store_true")
    mode.add_argument("--legacy-replay", type=Path, help="Read historical Judge files only")
    args = parser.parse_args()
    folder = args.replay or args.prepare or args.legacy_replay
    if args.deepseek and (folder or args.split != "dev"):
        parser.error("--deepseek is only available for new Dev runs")
    if args.deepseek and not deepseek_key():
        parser.error("Missing DEEPSEEK_API_KEY in environment, .env or .env.example")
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
        folder = ROOT / "evaluation/runs" / ("baseline_" + datetime.now().strftime("%Y%m%d_%H%M%S_%f"))
        print("Run:", folder, flush=True)
        capture(folder, select(cases, args.split, args.id), corpus, chunks, deepseek=args.deepseek)
        if args.capture_only:
            return 0
    return report(folder, corpus, chunks, cases, prepare=not (args.replay or args.legacy_replay),
                  legacy=bool(args.legacy_replay))


def report(folder, corpus, chunks, cases, *, prepare, legacy=False):
    manifest = json.loads((folder / "manifest.json").read_bytes())
    selected = select(cases, manifest["split"], manifest["question_ids"] if manifest["split"] == "dev" else [])
    if (not manifest.get("finished_at") or manifest["dataset_sha256"] != hash_file(RELEASE)
            or manifest["knowledge_snapshot"] != corpus.identity
            or manifest["question_ids"] != [q.question_id for q in selected]
            or any(hash_file(corpus.path / name) != digest
                   for name, digest in manifest["knowledge_files_sha256"].items())):
        raise ValueError("Incomplete or mismatched capture")
    from .baseline_score import score_run
    rows = ((case, read_case(folder, manifest, case)) for case in selected)
    return score_run(folder, rows, chunks, manifest, prepare=prepare, legacy=legacy)


if __name__ == "__main__":
    raise SystemExit(main())
