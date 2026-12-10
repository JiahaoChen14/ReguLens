"""Validate, materialize and publish a coherent knowledge snapshot."""
import hashlib
import json
import os
import sqlite3
import tempfile
from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .legal_chunks import DEFAULT_HARD, DEFAULT_SOFT, SCHEMA_VERSION, distribution, make_chunks
from .legal_references import extract_references
from .legal_structure import parse_document, stable_id

ROOT = Path(__file__).resolve().parents[2]
ADDRESS = "chapter section article paragraph point subpoint annex definition recital".split()
JSON_TABLES = ("legal_nodes", "chunks", "bilingual_mapping", "legal_references", "parse_issues")
DB_NAME = "knowledge.sqlite3"

SCHEMA = """
CREATE TABLE documents(
    document_id TEXT PRIMARY KEY, celex TEXT NOT NULL, language TEXT NOT NULL,
    document_version TEXT NOT NULL, language_version TEXT NOT NULL,
    document_kind TEXT NOT NULL, data_json TEXT NOT NULL
);
CREATE INDEX document_lookup ON documents(celex, language, document_version);
CREATE TABLE legal_nodes(
    node_id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents,
    celex TEXT NOT NULL, language TEXT NOT NULL, document_version TEXT NOT NULL,
    node_type TEXT NOT NULL, number_key TEXT, structure_path TEXT NOT NULL,
    parent_node_id TEXT REFERENCES legal_nodes, sibling_order INTEGER NOT NULL,
    chapter TEXT, section TEXT, article TEXT, paragraph TEXT, point TEXT, subpoint TEXT,
    annex TEXT, definition TEXT, recital TEXT, data_json TEXT NOT NULL,
    UNIQUE(document_id, structure_path)
);
CREATE INDEX node_parent ON legal_nodes(parent_node_id, sibling_order);
CREATE INDEX node_article ON legal_nodes(language, article, paragraph, point, document_version);
CREATE INDEX node_annex ON legal_nodes(language, annex, point, document_version);
CREATE INDEX node_path ON legal_nodes(structure_path, celex);
CREATE INDEX node_version ON legal_nodes(celex, language, document_version);
CREATE INDEX node_point ON legal_nodes(point);
CREATE INDEX node_paragraph ON legal_nodes(paragraph);
CREATE INDEX node_annex_only ON legal_nodes(annex);
CREATE TABLE chunks(
    chunk_id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents,
    source_node_id TEXT NOT NULL REFERENCES legal_nodes, parent_chunk_id TEXT REFERENCES chunks,
    celex TEXT NOT NULL, language TEXT NOT NULL, document_version TEXT NOT NULL,
    structure_path TEXT NOT NULL, retrievable INTEGER NOT NULL, chapter TEXT, section TEXT,
    article TEXT, paragraph TEXT, point TEXT, subpoint TEXT, annex TEXT, definition TEXT, recital TEXT,
    data_json TEXT NOT NULL, UNIQUE(document_id, structure_path)
);
CREATE INDEX chunk_article ON chunks(language, article, paragraph, point, document_version);
CREATE INDEX chunk_annex ON chunks(language, annex, point, document_version);
CREATE INDEX chunk_point ON chunks(point);
CREATE INDEX chunk_parent ON chunks(parent_chunk_id);
CREATE INDEX chunk_path ON chunks(structure_path);
CREATE INDEX chunk_version ON chunks(celex, language, document_version);
CREATE INDEX chunk_paragraph ON chunks(paragraph);
CREATE INDEX chunk_annex_only ON chunks(annex);
CREATE TABLE chunk_nodes(
    chunk_id TEXT NOT NULL REFERENCES chunks, node_id TEXT NOT NULL REFERENCES legal_nodes,
    PRIMARY KEY(chunk_id, node_id)
);
CREATE TABLE bilingual_mapping(
    mapping_id TEXT PRIMARY KEY, celex TEXT NOT NULL, structure_path TEXT NOT NULL,
    de_node_id TEXT REFERENCES legal_nodes, en_node_id TEXT REFERENCES legal_nodes,
    status TEXT NOT NULL CHECK(status IN ('structural_match','verified','needs_review','unmatched')),
    data_json TEXT NOT NULL
);
CREATE INDEX mapping_de ON bilingual_mapping(de_node_id);
CREATE INDEX mapping_en ON bilingual_mapping(en_node_id);
CREATE TABLE legal_references(
    reference_id TEXT PRIMARY KEY, source_node_id TEXT NOT NULL REFERENCES legal_nodes,
    source_chunk_id TEXT REFERENCES chunks, target_document_id TEXT REFERENCES documents,
    target_celex TEXT, target_node_id TEXT REFERENCES legal_nodes, resolution_status TEXT NOT NULL,
    reference_type TEXT NOT NULL, data_json TEXT NOT NULL
);
CREATE INDEX reference_source ON legal_references(source_node_id, resolution_status);
CREATE INDEX reference_target ON legal_references(target_node_id, resolution_status);
CREATE TABLE parse_issues(
    issue_id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents,
    node_id TEXT REFERENCES legal_nodes, kind TEXT NOT NULL, data_json TEXT NOT NULL
);
CREATE INDEX issue_kind ON parse_issues(kind, document_id);
CREATE TABLE build_runs(
    build_id TEXT PRIMARY KEY, built_at_utc TEXT NOT NULL, chunk_schema_version TEXT NOT NULL,
    data_json TEXT NOT NULL
);
"""

COLUMNS = {
    "documents": "document_id celex language document_version language_version document_kind".split(),
    "legal_nodes": ("node_id document_id celex language document_version node_type number_key "
                    "structure_path parent_node_id sibling_order").split() + ADDRESS,
    "chunks": ("chunk_id document_id source_node_id parent_chunk_id celex language document_version "
               "structure_path retrievable").split() + ADDRESS,
    "bilingual_mapping": "mapping_id celex structure_path de_node_id en_node_id status".split(),
    "legal_references": ("reference_id source_node_id source_chunk_id target_document_id target_celex "
                         "target_node_id resolution_status reference_type").split(),
    "parse_issues": "issue_id document_id node_id kind".split(),
    "build_runs": "build_id built_at_utc chunk_schema_version".split(),
}


def encode(record):
    return json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def align_nodes(nodes):
    groups = defaultdict(dict)
    shape = defaultdict(list)
    for n in nodes:
        if n["node_type"] != "metadata":
            shape[n["parent_node_id"]].append((n["node_type"], n["number_key"]))
            key = n["celex"], n["structure_path"]
            if n["language"] in groups[key]:
                raise ValueError(f"Multiple language versions for bilingual path: {key}")
            groups[key][n["language"]] = n
    records = []
    for (celex, path), pair in sorted(groups.items()):
        de, en = pair.get("de"), pair.get("en")
        ids = [n["node_id"] if n else None for n in (de, en)]
        if not (de and en):
            status, reason = "unmatched", "counterpart_path_absent"
        elif (de["node_type"] in {"unknown", "text_block", "note", "quotation"}
              or "~" in path or shape[ids[0]] != shape[ids[1]]
              or de["node_type"] in {"point", "subpoint"} and not de["number_key"]):
            status, reason = "needs_review", "positional_or_children_differ"
        else:
            status, reason = "structural_match", "number_or_named_structure"
        records.append(dict(mapping_id=stable_id(celex, path, *ids), celex=celex, structure_path=path,
                            de_node_id=ids[0], en_node_id=ids[1], status=status, reason=reason,
                            de_version=de["document_version"] if de else None,
                            en_version=en["document_version"] if en else None))
    return records


def collect(soft, hard):
    manifest_path = ROOT / "data/raw/manifest.json"
    manifest_bytes = manifest_path.read_bytes()
    manifest = json.loads(manifest_bytes.decode("utf-8-sig"))
    entries = []
    for records, celex in ((manifest["documents"], "02024R1689-20260727"),
                           (manifest.get("original_documents", []), "32024R1689")):
        matching = [entry for entry in records if entry["language"] == "en" and entry["celex"] == celex]
        if len(matching) != 1:
            raise ValueError(f"Expected one English source for {celex}, found {len(matching)}")
        entries.extend(matching)
    inputs = {}
    for entry in entries:
        for f in entry["files"]:
            path = (ROOT / f["path"]).resolve()
            if not path.is_relative_to(ROOT / "data/raw"):
                raise ValueError(f"Invalid source path: {f['path']}")
            data = path.read_bytes()
            actual = hashlib.sha256(data).hexdigest()
            if actual != f["sha256"]:
                raise ValueError(f"SHA256 mismatch: {f['path']}")
            inputs[f["path"]] = actual
    tables = {name: [] for name in ("documents", *JSON_TABLES)}
    stats = dict(raw_file_count=len(inputs), documents=[], soft_characters=soft, hard_characters=hard,
                 length_unit="Unicode code points")
    for entry in sorted(entries, key=lambda e: (e["celex"], e["language"])):
        by_path = {f["path"]: f for f in entry["files"]}
        paths = entry.get("legal_files") or [
            p for p in by_path if p.endswith(".xml") and not p.endswith(".doc.xml")]
        if not paths:
            raise ValueError("Manifest document has no legal XML")
        document, nodes, issues, coverage = parse_document(ROOT, entry, [by_path[p] for p in paths])
        if document["document_kind"] == "original":
            # Keep each recital and its descendants under their original source IDs.
            nodes = [node for node in nodes if node["recital"]]
            recitals = [node for node in nodes if node["node_type"] == "recital"]
            if [node["recital"] for node in recitals] != list(map(str, range(1, 181))):
                raise ValueError("Expected the complete English recital sequence (1–180)")
            for node in recitals:
                node["parent_node_id"] = None
            kept_ids = {node["node_id"] for node in nodes}
            issues = [issue for issue in issues if issue["node_id"] in kept_ids]
        chunks, chunk_issues, pre_split = make_chunks(nodes, soft, hard)
        tables["documents"].append(document)
        tables["legal_nodes"].extend(nodes)
        tables["chunks"].extend(chunks)
        tables["parse_issues"].extend(issues + chunk_issues)
        stats["documents"].append(dict(celex=document["celex"], language=document["language"],
                                       version=document["document_version"], legal_nodes=len(nodes),
                                       node_types=dict(Counter(n["node_type"] for n in nodes)),
                                       chunks=distribution([len(c["text"]) for c in chunks if c["retrievable"]], soft, hard),
                                       split_containers=sum(not c["retrievable"] for c in chunks),
                                       candidate_lengths=distribution(pre_split, soft, hard),
                                       coverage=coverage, raw_files=len(by_path)))
    refs = extract_references(tables["documents"], tables["legal_nodes"], tables["chunks"])
    tables["legal_references"] = refs
    # Leave the legacy table empty for compatibility with the snapshot schema.
    for issue in tables["parse_issues"]:
        issue["issue_id"] = stable_id(issue)
    stats.update(chunks=distribution([len(c["text"]) for c in tables["chunks"] if c["retrievable"]], soft, hard),
                 node_count=len(tables["legal_nodes"]),
                 references=dict(Counter(r["resolution_status"] for r in refs)),
                 reference_types=dict(Counter(r["reference_type"] for r in refs)),
                 issues=dict(Counter(i["kind"] for i in tables["parse_issues"])))
    validate_records(tables)
    run = dict(build_id=stable_id(datetime.now(timezone.utc).isoformat(), inputs),
               built_at_utc=datetime.now(timezone.utc).isoformat(), chunk_schema_version=SCHEMA_VERSION,
               input_hashes=inputs, manifest_sha256=hashlib.sha256(manifest_bytes).hexdigest(),
               statistics=stats, validation="passed")
    tables["build_runs"] = [run]
    return tables, run


def validate_records(tables):
    nodes = {n["node_id"]: n for n in tables["legal_nodes"]}
    segments = {s["segment_id"]: (n, s) for n in nodes.values() for s in n["text_segments"]}
    chunks = {c["chunk_id"]: c for c in tables["chunks"]}
    for chunk in chunks.values():
        n = nodes[chunk["source_node_id"]]
        parent = chunks.get(chunk["parent_chunk_id"])
        if parent and (parent["retrievable"] or not chunk["structure_path"].startswith(parent["structure_path"] + "/")):
            raise ValueError(f"Invalid parent chunk: {chunk['chunk_id']}")
        for sid in chunk["source_segment_ids"]:
            s = segments[sid][0]
            if s["document_id"] != n["document_id"] or not (
                s["structure_path"] == n["structure_path"] or s["structure_path"].startswith(n["structure_path"] + "/")
                or sid in chunk["included_context_segment_ids"] and (
                    n["structure_path"].startswith(s["structure_path"] + "/")
                    or s["node_type"] == "heading"
                    and n["structure_path"].startswith(nodes[s["parent_node_id"]]["structure_path"] + "/")
                )
            ):
                raise ValueError(f"Invalid segment owner: {sid}")
    for ref in tables["legal_references"]:
        node, segment = segments[ref["source_segment_id"]]
        chunk = chunks.get(ref["source_chunk_id"])
        target = nodes.get(ref["target_node_id"])
        if (node["node_id"] != ref["source_node_id"]
                or segment["raw_text"][ref["start_char"]:ref["end_char"]] != ref["reference_text"]
                or chunk and ref["source_segment_id"] not in chunk["source_segment_ids"]
                or target and target["document_id"] != ref["target_document_id"]):
            raise ValueError(f"Invalid reference: {ref['reference_id']}")


def materialize(directory, tables, run):
    with closing(sqlite3.connect(directory / DB_NAME)) as con, con:
        con.execute("PRAGMA foreign_keys=ON")
        con.executescript(SCHEMA)
        for table, rows in tables.items():
            columns = COLUMNS[table]
            params = ",".join("?" for _ in range(len(columns) + 1))
            lines = [encode(row) for row in rows]
            con.executemany(f"INSERT INTO {table} ({','.join(columns)},data_json) VALUES ({params})",
                            ((*[r[col] for col in columns], value) for r, value in zip(rows, lines)))
            if table in JSON_TABLES:
                target = directory / f"{table}.jsonl"
                target.write_text("".join(line + "\n" for line in lines), encoding="utf-8", newline="\n")
                with target.open(encoding="utf-8") as stream:
                    for row, line in zip(con.execute(f"SELECT data_json FROM {table} ORDER BY rowid"), stream, strict=True):
                        if row[0] != line.rstrip("\n"):
                            raise ValueError(f"JSONL/SQLite mismatch: {table}")
        owners = {s["segment_id"]: n["node_id"] for n in tables["legal_nodes"] for s in n["text_segments"]}
        con.executemany("INSERT INTO chunk_nodes VALUES (?,?)", (
            (c["chunk_id"], owner) for c in tables["chunks"] if c["retrievable"]
            for owner in sorted({c["source_node_id"], *(owners[sid] for sid in c["source_segment_ids"])})
        ))
        if con.execute("PRAGMA integrity_check").fetchall() != [("ok",)] or con.execute("PRAGMA foreign_key_check").fetchall():
            raise ValueError("SQLite validation failed")
    (directory / "build_report.json").write_text(json.dumps(run, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def publish(output, tables, run):
    """Atomically switch a single pointer after sealing a complete snapshot."""
    output.mkdir(parents=True, exist_ok=True)
    snapshots = output / "snapshots"
    snapshots.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".build-", dir=snapshots) as tmp:
        tmp = Path(tmp)
        stage = tmp / "snapshot"
        stage.mkdir()
        materialize(stage, tables, run)
        name = run["build_id"]
        snapshot = snapshots / name
        stage.rename(snapshot)
        pointer = tmp / "current.json"
        pointer.write_text(encode({"snapshot": name}) + "\n", encoding="utf-8")
        os.replace(pointer, output / "current.json")
    return snapshot


def build(output=None, *, soft=DEFAULT_SOFT, hard=DEFAULT_HARD):
    tables, run = collect(soft, hard)
    publish(Path(output or ROOT / "data/processed"), tables, run)
    return [c for c in tables["chunks"] if c["retrievable"]]
