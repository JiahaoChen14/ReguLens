"""Safe provenance for Stage 05 experiment manifests."""

from dataclasses import asdict
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
import json
from pathlib import Path
import platform
import subprocess

from regulens.agent import PROMPTS
from regulens.knowledge_build import ROOT
from regulens.retrieval_data import hash_file
from regulens.retrieval_models import model_revision


DEPS = ("langgraph", "pydantic", "qdrant-client", "torch", "transformers", "httpx",
        "ragas", "openai", "instructor", "langchain-community", "numpy")


def versions():
    result = {"python": platform.python_version()}
    for package in DEPS:
        try:
            result[package] = version(package)
        except PackageNotFoundError:
            result[package] = None
    return result


def object_digest(value):
    return sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
                  .encode("utf-8")).hexdigest()


def case_digest(case):
    annotation = case.model_dump(mode="json", exclude={"review", "verification_status"})
    # Initial engineering captures used the short Formex version in the case header.
    # Keep those captures replayable. Evidence entries retain their exact coordinates.
    annotation["document_version"] = annotation["document_version"].removesuffix(".0")
    return object_digest(annotation)


def code_hashes():
    return {p.name: hash_file(p) for p in sorted(Path(__file__).parent.glob("*.py"))}


def provenance(config, corpus, agent_config, model, mode, stages, cutoffs):
    try:
        git = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True,
                             capture_output=True, check=True).stdout.strip()
        dirty = bool(subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, text=True,
                                    capture_output=True, check=True).stdout.strip())
    except (OSError, subprocess.SubprocessError):
        git, dirty = None, None
    retrieval = {key: getattr(config, key) for key in ("collection", "timeout_seconds", "dense_top_k",
                                                        "bm25_top_k", "rrf_k", "top_k")}
    for name, checkpoint in (("embedding", "pytorch_model.bin"), ("reranker", "model.safetensors")):
        model_config = getattr(config, name)
        retrieval[name] = {key: getattr(model_config, key) for key in ("name", "max_length", "batch_size")}
        use_model = bool(model) or ("retrieval" in stages and mode != "bm25"
                                    and (name == "embedding" or mode == "hybrid_rerank"))
        retrieval[name]["used"] = use_model
        retrieval[name]["revision_sha256"] = model_revision(model_config.path, checkpoint) if use_model else None
    return {
        "knowledge_snapshot": corpus.identity,
        "knowledge_files_sha256": {name: hash_file(corpus.path / name)
                                   for name in ("knowledge.sqlite3", "legal_references.jsonl", "legal_nodes.jsonl")},
        "retrieval": retrieval | {"evaluation_mode": mode, "cutoffs": list(cutoffs)},
        "agent": asdict(agent_config),
        "agent_model": {"provider": model.provider, "model": model.model, "context": model.context} if model else None,
        "prompt_sha256": {p.name: hash_file(p) for p in sorted(PROMPTS.glob("*.txt"))},
        "dependencies": versions(), "git_commit": git, "git_dirty": dirty,
        "evaluation_code_sha256": code_hashes(),
    }
