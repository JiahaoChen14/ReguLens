"""Read the ReguLens knowledge base without depending on SQLite table layouts."""
import json
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from .knowledge_build import DB_NAME, ROOT, build
from .legal_structure import annex_key, number_key

DEFAULT_DB = ROOT / "data/processed" / DB_NAME
CONSOLIDATED = "02024R1689-20260727"


def active_snapshot(output=None):
    """Return the directory containing the current committed JSONL/SQLite snapshot."""
    output = Path(output or DEFAULT_DB.parent)
    pointer = output / "current.json"
    if not pointer.is_file():
        return output
    name = json.loads(pointer.read_text(encoding="utf-8"))["snapshot"]
    if re.fullmatch(r"[a-f0-9]{64}", name) is None:
        raise ValueError(f"Invalid snapshot pointer: {pointer}")
    snapshot = output / "snapshots" / name
    if not (snapshot / DB_NAME).is_file():
        raise FileNotFoundError(snapshot / DB_NAME)
    return snapshot


def db_path(db=None):
    """Resolve a processed directory, a legacy entry path, or a specific snapshot DB."""
    path = Path(db or DEFAULT_DB)
    if path.is_dir():
        return active_snapshot(path) / DB_NAME
    if path.name == DB_NAME:
        return active_snapshot(path.parent) / path.name
    return path


def _read(db, sql, values=()):
    uri = db_path(db).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as con:
        return [json.loads(row[0]) for row in con.execute(sql, values)]


def _filters(language, version, celex, all_versions):
    clauses, values = [], []
    if celex is None and version is None and not all_versions:
        celex = CONSOLIDATED
    if language is not None:
        clauses.append("item.language = ?")
        values.append(language.lower())
    if celex is not None:
        clauses.append("item.celex = ?")
        values.append(celex)
    if version is not None:
        clauses.append("(item.document_version = ? OR d.language_version = ?)")
        values.extend((str(version), str(version)))
    return clauses, values


def query(db=None, *, language=None, article=None, paragraph=None, point=None, annex=None,
          version=None, celex=None, all_versions=False):
    """Return retrieval chunks in build order. Legacy version labels remain accepted.

    The default corpus is the pinned consolidation. Pass celex="32024R1689" for
    the OJ recital supplement, or all_versions=True for both sources. Annex accepts Roman or
    one-based Arabic numbers. A point may be contained in a paragraph chunk.
    """
    clauses, values = _filters(language, version, celex, all_versions)
    clauses.append("item.retrievable = 1")
    for field, value in (("article", article), ("paragraph", paragraph), ("annex", annex)):
        if value is not None:
            clauses.append(f"item.{field} = ?")
            values.append(annex_key(value) if field == "annex" else number_key(str(value)))
    if point is not None:
        clauses.append("""EXISTS (
            SELECT 1 FROM chunk_nodes cn JOIN legal_nodes n ON n.node_id=cn.node_id
            WHERE cn.chunk_id=item.chunk_id AND (n.point=? OR n.subpoint=? OR n.definition=?)
        )""")
        values.extend((number_key(str(point)),) * 3)
    return _read(db, "SELECT item.data_json FROM chunks item JOIN documents d USING(document_id) WHERE "
                 + " AND ".join(clauses) + " ORDER BY item.rowid", values)


def _get(db, table, column, value):
    rows = _read(db, f"SELECT data_json FROM {table} WHERE {column} = ?", (value,))
    return rows[0] if rows else None


def get_node(db, node_id):
    """Return a legal node or None."""
    return _get(db, "legal_nodes", "node_id", node_id)


def get_chunk(db, chunk_id):
    """Return a retrieval chunk or split container by ID, or None."""
    return _get(db, "chunks", "chunk_id", chunk_id)


def _get_provision(db, kind, article, paragraph, language, version, celex, all_versions):
    clauses, values = _filters(language, version, celex, all_versions)
    clauses.extend(("item.node_type = ?", "item.article = ?"))
    values.extend((kind, number_key(str(article))))
    if paragraph is not None:
        clauses.append("item.paragraph = ?")
        values.append(number_key(str(paragraph)))
    return _read(db, "SELECT item.data_json FROM legal_nodes item JOIN documents d USING(document_id) WHERE "
                 + " AND ".join(clauses) + " ORDER BY item.rowid", values)


def get_article(db, article, language=None, version=None, *, celex=None, all_versions=False):
    """Return matching Article nodes for the selected corpus."""
    return _get_provision(db, "article", article, None, language, version, celex, all_versions)


def get_paragraph(db, article, paragraph, language=None, version=None, *, celex=None, all_versions=False):
    """Return matching numbered Paragraph nodes for the selected corpus."""
    return _get_provision(db, "paragraph", article, paragraph, language, version, celex, all_versions)


def get_parent(db, node_id):
    """Return the parent legal node, or None for a root or missing node."""
    return next(iter(
        _read(db, "SELECT p.data_json FROM legal_nodes p JOIN legal_nodes n ON n.parent_node_id=p.node_id "
              "WHERE n.node_id=?", (node_id,))), None)


def get_children(db, node_id):
    """Return direct legal children in Formex order."""
    return _read(db, "SELECT data_json FROM legal_nodes WHERE parent_node_id = ? ORDER BY sibling_order", (node_id,))


def get_references(db, node_id, *, incoming=False):
    """Return outgoing references by default, or incoming resolved links."""
    column = "target_node_id" if incoming else "source_node_id"
    return _read(db, f"SELECT data_json FROM legal_references WHERE {column} = ? ORDER BY rowid", (node_id,))


def get_bilingual_match(db, node_id):
    """Return the alignment record, with status and IDs, or None."""
    rows = _read(db, "SELECT data_json FROM bilingual_mapping WHERE de_node_id=? OR en_node_id=?", (node_id, node_id))
    return rows[0] if rows else None
