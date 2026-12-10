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

    @property
    def manifest(self) -> Path:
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
    return RetrievalConfig(
        url, collection, positive(qdrant["timeout_seconds"], "timeout_seconds"),
        ROOT / os.getenv("REGULENS_INDEX_DIR", values["index"]["directory"]),
        model("embedding", "REGULENS_EMBEDDING_PATH"),
        model("reranker", "REGULENS_RERANKER_PATH"),
        **{key: positive(values["ranking"][key], key)
           for key in ("dense_top_k", "bm25_top_k", "rrf_k", "top_k")},
    )
