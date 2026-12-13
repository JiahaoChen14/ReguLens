"""Shared snapshot identity, provenance, and equality filters."""
from dataclasses import dataclass
from collections.abc import Mapping
import hashlib
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from uuid import NAMESPACE_URL, uuid5

from .knowledge import active_snapshot, query
from .knowledge_build import ROOT
from .legal_structure import annex_key, number_key

KEYWORD_FIELDS = (
    "article", "paragraph", "celex", "language", "annex", "recital", "point",
    "subpoint", "definition", "chapter", "section", "document_version",
    "unit_type", "chunk_id", "chunk_hash", "source", "source_file",
)
ALIASES = {"CELEX": "celex", "regulation_version": "document_version"}
NUMBER_FIELDS = {"article", "paragraph", "recital", "point", "subpoint", "definition"}


class IndexStateError(RuntimeError):
    """The index is missing, stale, or inconsistent. Run the index build command."""


def hash_file(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False, suffix=".tmp") as stream:
        temporary = Path(stream.name)
        try:
            stream.write(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False).encode("utf-8"))
            stream.flush()
        except BaseException:
            stream.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


@dataclass(frozen=True)
class Corpus:
    path: Path
    sha256: str

    @classmethod
    def pinned(cls, version):
        if not re.fullmatch("[a-f0-9]{64}", version):
            raise ValueError("Invalid pinned corpus")
        snapshot = ROOT / "data/processed/snapshots" / version
        return cls(snapshot, hash_file(snapshot / "chunks.jsonl"))

    @classmethod
    def active(cls):
        snapshot = active_snapshot()
        if snapshot.parent.name != "snapshots":
            raise IndexStateError("No published Stage 02 snapshot")
        return cls(snapshot, hash_file(snapshot / "chunks.jsonl"))

    @property
    def identity(self):
        return {"data_version": self.path.name, "data_sha256": self.sha256}

    def chunks(self):
        with (self.path / "chunks.jsonl").open(encoding="utf-8") as stream:
            rows = [json.loads(line) for line in stream if line.strip()]
        selected = [row for row in rows if row["language"] == "en" and row["retrievable"]]
        sqlite_rows = query(self.path, language="en", all_versions=True)
        chunk_ids = {row["chunk_id"] for row in selected}
        if (not selected or len(chunk_ids) != len(selected)
                or {r["chunk_id"]: r for r in selected} != {r["chunk_id"]: r for r in sqlite_rows}
                or hash_file(self.path / "chunks.jsonl") != self.sha256):
            raise IndexStateError("Stage 02 JSONL and SQLite do not define the same stable English corpus")
        return [payload(row) for row in sorted(selected, key=lambda row: row["chunk_id"])]


def payload(chunk):
    return {
        **chunk,
        "source": chunk["source_url"],
        "CELEX": chunk["celex"],
        "regulation_version": chunk["document_version"],
        "chunk_hash": hashlib.sha256(chunk["text"].encode("utf-8")).hexdigest(),
    }


def point_id(chunk_id: str) -> str:
    return str(uuid5(NAMESPACE_URL, "urn:regulens:chunk:" + chunk_id))


def contextual_text(chunk) -> str:
    locations = []
    for field in ("article", "annex", "recital"):
        if chunk.get(field):
            location = f"{field.title()} {chunk[field]}"
            if field == "article" and chunk.get("paragraph"):
                location += f"({chunk['paragraph']})"
            locations.append(location)
    titles = dict.fromkeys(entry["title"] for entry in chunk.get("context", []) if entry.get("title"))
    if chunk.get("title"):
        titles[chunk["title"]] = None
    return "\n".join([*locations, *titles, chunk["text"]])


def filters(article_filter=None, metadata_filter=None) -> dict[str, str]:
    if metadata_filter is not None and not isinstance(metadata_filter, Mapping):
        raise ValueError("metadata_filter must map field names to exact values")
    result = {}
    terms = list((metadata_filter or {}).items())
    if article_filter is not None:
        terms.append(("article", article_filter))
    for field, value in terms:
        if not isinstance(field, str):
            raise ValueError("Filter field names must be strings")
        field = ALIASES.get(field, field)
        if field not in KEYWORD_FIELDS or type(value) not in (str, int):
            raise ValueError(f"Unsupported filter {field!r}. Expected an indexed field and a string or integer")
        value = str(value).strip()
        if field in NUMBER_FIELDS:
            value = number_key(value)
        elif field == "annex":
            value = annex_key(value)
        elif field == "language":
            value = value.lower()
        if not value or result.get(field, value) != value:
            raise ValueError(f"Empty or conflicting filter for {field}")
        result[field] = value
    return result
