"""Configuration for the Stage 03 retriever."""
from dataclasses import dataclass
import os
from pathlib import Path
import re
import tomllib
from urllib.parse import urlparse

from .config import load_env_file
from .knowledge_build import ROOT


@dataclass(frozen=True)
class ModelConfig:
    path: Path
    name: str
    batch_size: int
    max_length: int


@dataclass(frozen=True)
class StructuralConfig:
    enabled: bool = False
    max_tokens: int = 768
    ce_query_mode: str = "target_query"


@dataclass(frozen=True)
class RetrievalConfig:
    url: str
    collection: str
    timeout_seconds: int
    directory: Path
    embedding: ModelConfig
    reranker: ModelConfig
    dense_top_k: int
    bm25_top_k: int
    rrf_k: int
    top_k: int
    structural: StructuralConfig = StructuralConfig()
    target_planner: str = "legacy"
    evidence_recovery: bool = False
    # Only historical replay can opt in. Never set from production TOML or env.
    replay_snapshot: str | None = None

    @property
    def manifest(self) -> Path:
        if self.replay_snapshot:
            if not re.fullmatch("[a-f0-9]{64}", self.replay_snapshot):
                raise ValueError("Invalid replay snapshot")
            return self.directory / self.collection / f"manifest-{self.replay_snapshot}.json"
        return self.directory / self.collection / "manifest.json"


def positive(value: int, field: str) -> int:
    if type(value) is not int or value < 1:
        raise ValueError(f"{field} must be a positive integer")
    return value


def load_retrieval_config(path: Path | None = None) -> RetrievalConfig:
    load_env_file(ROOT / ".env")
    config_path = Path(path or ROOT / "config/retrieval.toml")
    with config_path.open("rb") as stream:
        values = tomllib.load(stream)

    def model(section, env):
        row = values[section]
        return ModelConfig(
            ROOT / os.getenv(env, row["path"]), row["name"],
            positive(row["batch_size"], f"{section}.batch_size"),
            positive(row["max_length"], f"{section}.max_length"),
        )

    qdrant = values["qdrant"]
    url = os.getenv("REGULENS_QDRANT_URL", qdrant["url"]).rstrip("/")
    if urlparse(url).scheme not in {"http", "https"} or not urlparse(url).hostname:
        raise ValueError("Qdrant requires an HTTP(S) server URL")
    collection = os.getenv("REGULENS_QDRANT_COLLECTION", qdrant["collection"])
    if re.fullmatch(r"[a-zA-Z0-9_-]{1,120}", collection) is None:
        raise ValueError("Invalid Qdrant collection name")
    structure = values.get("structural", {})
    enabled = os.getenv("REGULENS_STRUCTURAL_ENABLED", str(structure.get("enabled", False))).lower()
    ce_mode = structure.get("ce_query_mode", "target_query")
    if enabled not in {"true", "false"} or ce_mode not in {"target_query", "global_query"}:
        raise ValueError("Invalid structural retrieval settings")
    planner = os.getenv("REGULENS_TARGET_PLANNER", values.get("target_planner", {}).get("mode", "legacy"))
    if planner not in {"legacy", "bilingual"}:
        raise ValueError("Invalid target_planner.mode")
    recovery = os.getenv("REGULENS_EVIDENCE_RECOVERY",
                         str(values.get("evidence", {}).get("recovery", False))).lower()
    if recovery not in {"true", "false"}:
        raise ValueError("Invalid evidence.recovery setting")
    return RetrievalConfig(
        url, collection, positive(qdrant["timeout_seconds"], "timeout_seconds"),
        ROOT / os.getenv("REGULENS_INDEX_DIR", values["index"]["directory"]),
        model("embedding", "REGULENS_EMBEDDING_PATH"),
        model("reranker", "REGULENS_RERANKER_PATH"),
        **{key: positive(values["ranking"][key], key)
           for key in ("dense_top_k", "bm25_top_k", "rrf_k", "top_k")},
        structural=StructuralConfig(enabled == "true",
                                    positive(structure.get("max_tokens", 768), "structural.max_tokens"),
                                    ce_mode),
        target_planner=planner,
        evidence_recovery=recovery == "true",
    )
