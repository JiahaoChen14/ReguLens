"""Prepare the pinned EU AI Act benchmark against a specific English snapshot."""
from collections import Counter, defaultdict
import json
import re
import unicodedata
import xml.etree.ElementTree as ET

from .knowledge import CONSOLIDATED
from .knowledge_build import ROOT
from .retrieval_data import hash_file

REVISION = "0b10dff415e219add516b5b628e9ac753baae268"
REPOSITORY = "https://github.com/aghasalim/eu-ai-act-rag"
FILES = ("qa_set.jsonl", "qa_amended.jsonl", "qa_extended.jsonl")
FILE_HASHES = {
    "qa_set.jsonl": "f57c017b1f4bdc3b59e28ee646f7e192e2954d013d9cc10455daa2435a60d9cb",
    "qa_amended.jsonl": "d1db68423d7851cf6be52229b18a7d60f822a835b132d1e005b70fbb939c6afa",
    "qa_extended.jsonl": "e81d7b2b7441444f2e80567ad8e4f2b12ddec5b0caba54d334b7e7c4bf586688",
}
TYPES = ("single_hop", "multi_hop", "unanswerable")
ART = re.compile(r"art_(\d+[a-z]?)((?:\([a-z0-9]+\))*)")
ANX = re.compile(r"anx_([IVX]+)((?:\([a-z0-9]+\))*)")
MARKER = re.compile(r"(?m)^\s*\(([a-z0-9]+)\)\s+")


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_jsonl(path):
    with path.open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]


def normalized(text):
    text = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    return " ".join(text.split())


def checked_evidence(text):
    # Whitespace/case and Unicode typography may differ between upstream and Formex.
    return re.sub(r"(?<=\d)\s+(?=\d{3}\b)", "", normalized(text))


def coordinate(chunk):
    return {key: chunk[key] for key in (
        "chunk_id", "structure_path", "chunk_index", "source_file", "source_xml_locator", "chunk_hash",
    )}


def embedded_passage(text, labels):
    """Find a provision printed inside a parent chunk, down to its requested label."""
    for label in labels:
        markers = list(MARKER.finditer(text))
        matches = [i for i, marker in enumerate(markers) if marker[1] == label]
        if len(matches) != 1:
            return ""
        index = matches[0]
        marker = markers[index]
        # The Article 113(c) block contains roman-numbered points before (d).
        next_marker = next((following for following in markers[index + 1:]
                            if label != "c" or following[1] not in {"i", "ii"}), None)
        text = text[marker.end():next_marker.start() if next_marker else len(text)]
    return text.strip()


def reference_candidates(ref, chunks):
    article, annex = ART.fullmatch(ref), ANX.fullmatch(ref)
    match = article or annex
    if not match:
        return []
    number, locator = match.groups()
    labels = re.findall(r"\(([a-z0-9]+)\)", locator)
    if not labels:  # Article- or annex-only labels require reviewed passage evidence.
        return []
    base, *tail = labels
    candidates = []
    for chunk in chunks:
        if article and chunk["article"] == number:
            if number == "113":
                if not re.search(r"/subparagraph:3$", chunk["structure_path"]):
                    continue
                passage = embedded_passage(chunk["text"], labels)
                if passage:
                    candidates.append((chunk, passage, "embedded_provision"))
                continue
            field = "definition" if number == "3" else "paragraph"
            if chunk[field] != base:
                continue
        elif not (annex and chunk["annex"] == number and chunk["point"] == base):
            continue
        structured = [chunk[field] for field in (("point", "subpoint") if article else ("subpoint",))
                      if chunk[field] is not None]
        if structured[:len(tail)] != tail[:len(structured)]:
            continue
        remaining = tail[len(structured):]
        passage = embedded_passage(chunk["text"], remaining) if remaining else chunk["text"]
        if passage:
            candidates.append((chunk, passage, "embedded_provision" if remaining else "exact_metadata"))
    return candidates


def source_evidence(chunk, evidence):
    """Verify superscript evidence from the exact Formex node used by a chunk."""
    node = ET.parse(ROOT / chunk["source_file"]).find(chunk["source_xml_locator"])
    if node is None:
        raise ValueError(f"Missing evidence source node for {chunk['chunk_id']}")
    for item in node.iter("HT"):
        if item.get("TYPE") == "SUP" and item.text:
            item.text = "^" + item.text
    return checked_evidence(evidence) in checked_evidence("".join(node.itertext()))


def map_reference(ref, chunks, upstream, review=None, local_quote=None):
    candidates = reference_candidates(ref, chunks)
    if review and "passages" in review:
        by_path = defaultdict(list)
        for chunk in chunks:
            by_path[chunk["structure_path"]].append(chunk)
        selected = []
        for row in review["passages"]:
            matches = [chunk for chunk in by_path[row["path"]]
                       if checked_evidence(row["quote"]) in checked_evidence(chunk["text"])]
            if len(matches) != 1:
                raise ValueError(f"Reviewed evidence no longer resolves uniquely: {ref} {row['path']}")
            selected.append((matches[0], matches[0]["text"], "reviewed_passage"))
        candidates = selected
    local_matches = [c["chunk_id"] for c, passage, _ in candidates
                     if local_quote and checked_evidence(local_quote) in checked_evidence(passage)]
    if local_quote and len(local_matches) != 1:
        raise ValueError(f"Locally reviewed evidence no longer resolves uniquely: {ref}: {local_quote}")
    xml_quote = (review or {}).get("formex_evidence")
    xml_matches = [c["chunk_id"] for c, _, _ in candidates if xml_quote and source_evidence(c, xml_quote)]
    if xml_quote and len(xml_matches) != 1:
        raise ValueError(f"Formex evidence no longer resolves uniquely: {ref}: {xml_quote}")
    matched = [(quote, list(dict.fromkeys(
        c["chunk_id"] for c, passage, _ in candidates if checked_evidence(quote) in checked_evidence(passage)
    )) if quote != xml_quote else xml_matches) for quote in upstream]
    selected_ids = set(local_matches) | {chunk_id for _, ids in matched for chunk_id in ids}
    if not candidates:
        status = "no_exact_location"
    elif not review and len(candidates) > 1 and not selected_ids:
        status = "multiple_chunks_need_review"
    else:
        status = "mapped"
    if status == "mapped" and len(candidates) > 1 and not review:
        candidates = [entry for entry in candidates if entry[0]["chunk_id"] in selected_ids]
    return {
        "gold_ref": ref, "status": status,
        "method": sorted({method for _, _, method in candidates}) if status == "mapped" else [],
        "evidence_matches": [{"quote": quote, "chunk_ids": ids,
                              "origin": "formex_xml" if quote == xml_quote else "chunk_text"}
                             for quote, ids in matched if ids],
        "locally_reviewed_evidence": {"quote": local_quote, "chunk_ids": local_matches} if local_quote else None,
        "formex_evidence": {"quote": xml_quote, "chunk_ids": xml_matches} if xml_quote else None,
        "review": review,
        "chunks": [coordinate(c) for c, _, _ in candidates] if status == "mapped" else [],
        "candidate_paths": sorted({c["structure_path"] for c, _, _ in candidates}),
    }


def prepare(original, bilingual, fixtures, chunks):
    translations = read_json(bilingual / "translations_zh.json")
    reviews = read_json(fixtures / "mapping_reviews.json")
    local_quotes = read_json(fixtures / "original_evidence.json")
    manifest = {"repository": REPOSITORY, "revision": REVISION, "corpus_celex": CONSOLIDATED, "files": {}}
    raw_rows = []
    for filename in FILES:
        file = original / filename
        digest = hash_file(file)
        if digest != FILE_HASHES[filename]:
            raise ValueError(f"{filename} differs from the pinned upstream bytes")
        rows = read_jsonl(file)
        raw_rows.extend((filename, row) for row in rows)
        manifest["files"][filename] = {
            "sha256": digest, "count": len(rows), "types": dict(Counter(row["type"] for row in rows)),
            "with_evidence": sum(bool(row.get("evidence")) for row in rows),
        }
    ids = [row["id"] for _, row in raw_rows]
    if (len(ids) != len(set(ids)) or set(ids) != translations.keys()
            or not (reviews.keys() | local_quotes.keys()) <= set(ids)):
        raise ValueError("Duplicate original ID or inconsistent translation / review IDs")
    scoped = [chunk for chunk in chunks if chunk["celex"] == CONSOLIDATED]
    paired, mappings = [], []
    for filename, row in raw_rows:
        question_id, refs = row["id"], row["gold_refs"]
        if row["type"] not in TYPES or len(refs) != len(set(refs)):
            raise ValueError(f"{question_id}: invalid question type or duplicate gold reference")
        details = reviews.get(question_id, {})
        version = details.get("version", "current")
        if row.get("stale") and version == "current":
            raise ValueError(f"Missing version decision for {question_id}")
        reviewed_refs = details.get("references", {})
        local_refs = local_quotes.get(question_id, {})
        if not (reviewed_refs.keys() | local_refs.keys()) <= set(refs):
            raise ValueError(f"{question_id}: reviewed reference must come from upstream")
        if version == "superseded":
            mapped = [{"gold_ref": ref, "status": "excluded_superseded", "chunks": []} for ref in refs]
        else:
            mapped = [map_reference(ref, scoped, row.get("evidence", []), reviewed_refs.get(ref),
                                    local_refs.get(ref)) for ref in refs]
        unmatched = sorted(set(row.get("evidence", [])) - {
            item["quote"] for ref in mapped for item in ref.get("evidence_matches", [])
        })
        status = "mapped"
        if row["type"] == "unanswerable":
            if refs or row["gold_units"]:
                raise ValueError(f"Unanswerable question {question_id} has gold labels")
            status = "diagnostic"
        elif version == "superseded":
            status = "excluded_superseded"
        elif details.get("exclude"):
            status = details["exclude"]
        elif not mapped or any(ref["status"] != "mapped" for ref in mapped):
            status = "unmapped"
        elif unmatched and not details.get("evidence_note"):
            status = "unverified_evidence"
        paired.append({
            "question_id": question_id, "source_file": filename,
            "query_en": row["question"], "query_zh": translations[question_id], "query_type": row["type"],
            "gold_units": row["gold_units"], "gold_refs": refs, "reference": row["reference"],
            "evidence": row.get("evidence", []), "corpus_version": CONSOLIDATED,
            "translation_status": ("needs_human_review" if details.get("translation_note") else "project_derived"),
            "translation_note": details.get("translation_note"),
        })
        mappings.append({
            "question_id": question_id, "status": status, "version_status": version,
            "upstream_stale": row.get("stale"), "version_note": details.get("version_note"),
            "evidence_note": details.get("evidence_note"), "unmatched_upstream_evidence": unmatched,
            "gold_chunk_ids": sorted({c["chunk_id"] for ref in mapped for c in ref["chunks"]}),
            "references": mapped,
        })
    return manifest, paired, mappings
