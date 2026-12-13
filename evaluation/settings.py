"""Safe provenance for Stage 05 experiment manifests."""

from dataclasses import asdict
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
import platform
import re
import subprocess
from urllib.parse import urlsplit

from regulens.agent import PROMPTS
from regulens.bm25 import index_path
from regulens.knowledge_build import ROOT
from regulens.retrieval_data import hash_file
from regulens.retrieval_models import model_revision
from regulens.structural_chunks import StructuralCorpus, structural_index_config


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


def dataset_identity(release):
    return {"dataset_version": release.dataset_version, "dataset_sha256": release.sha256}


def endpoint_identity(endpoint):
    url = urlsplit(endpoint)
    if url.scheme not in {"http", "https"} or not url.hostname:
        raise ValueError("Model endpoint must be an HTTP(S) URL")
    port = url.port or (443 if url.scheme == "https" else 80)
    # Hash the normalized route without credentials, query parameters or fragments.
    return object_digest([url.scheme.lower(), url.hostname.lower(), port, url.path.rstrip("/")])


def declared_model_identity(prefix):
    digest = os.getenv(f"{prefix}_MODEL_DIGEST") or None
    if digest:
        digest = digest.lower().removeprefix("sha256:")
        if not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ValueError(f"{prefix}_MODEL_DIGEST must be a SHA-256 artifact digest")
    return {"model_version": os.getenv(f"{prefix}_MODEL_VERSION") or None, "model_digest": digest,
            "model_family": os.getenv(f"{prefix}_MODEL_FAMILY") or None}


def index_identity(config, corpus):
    payload = config.manifest.read_bytes() if config.manifest.is_file() else None
    index = json.loads(payload) if payload else {}
    bm25 = index_path(config, corpus)
    return {"logical_collection": config.collection, "physical_collection": index.get("physical_collection"),
            "manifest_sha256": sha256(payload).hexdigest() if payload else None, "data_sha256": index.get("data_sha256"),
            "bm25_file": bm25.name, "bm25_sha256": hash_file(bm25) if bm25.is_file() else None}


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
    use_structural = config.structural.enabled and (bool(model) or mode in {"hybrid", "hybrid_rerank"})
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
        "retrieval": retrieval | {"evaluation_mode": mode, "cutoffs": list(cutoffs),
                                  "structural": asdict(config.structural), "target_planner": config.target_planner,
                                  "evidence_recovery": config.evidence_recovery,
                                  "indexes": {"atomic": index_identity(config, corpus),
                                              "structural": index_identity(structural_index_config(config),
                                                                           StructuralCorpus(corpus, config))
                                              if use_structural else None}},
        "agent": asdict(agent_config),
        "agent_model": {"provider": model.provider, "model": model.model, "context": model.context,
                        "endpoint_identity": endpoint_identity(model.base_url),
                        **declared_model_identity("REGULENS_AGENT")} if model else None,
        "prompt_sha256": {p.name: hash_file(p) for p in sorted(PROMPTS.glob("*.txt"))},
        "agent_code_sha256": {p.name: hash_file(p) for p in sorted(PROMPTS.parent.glob("*.py"))},
        "dependencies": versions(), "git_commit": git, "git_dirty": dirty,
        "evaluation_code_sha256": code_hashes(),
    }
