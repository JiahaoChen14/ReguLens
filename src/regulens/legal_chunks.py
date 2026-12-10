"""Structure-first retrieval units with explicit split lineage."""
from collections import Counter, defaultdict
from math import ceil
from statistics import mean, median

from .legal_structure import ADDRESS, stable_id

SCHEMA_VERSION = "2.1.0"
DEFAULT_SOFT = 1800
DEFAULT_HARD = 3200
ATOMIC = {"recital", "definition", "table", "note", "quotation"}
SPLIT_CHILDREN = {"subparagraph", "point", "subpoint", "text_block"}
SUPPLEMENTARY = {"heading", "metadata", "note"}


def distribution(lengths, soft, hard):
    if not lengths:
        return {}
    values = sorted(lengths)
    return dict(count=len(values), min=values[0], max=values[-1], mean=round(mean(values), 2),
                median=median(values), p90=values[ceil(.90 * len(values)) - 1],
                p95=values[ceil(.95 * len(values)) - 1], above_soft=sum(x > soft for x in values),
                above_hard=sum(x > hard for x in values))


def make_chunks(nodes, soft=DEFAULT_SOFT, hard=DEFAULT_HARD):
    if not 0 < soft <= hard:
        raise ValueError("Expected 0 < soft <= hard")
    children = defaultdict(list)
    by_id = {node["node_id"]: node for node in nodes}
    for node in nodes:
        children[node["parent_node_id"]].append(node)
    chunks, issues, candidates = [], [], []

    def own(node):
        return [s for s in node["text_segments"] if s["text"].strip() or s["raw_text"].strip()]

    def segments(node):
        yield from own(node)
        for child in children[node["node_id"]]:
            if child["node_type"] != "metadata":
                yield from segments(child)

    def lineage(node):
        parent = by_id.get(node["parent_node_id"])
        while parent:
            kind = parent["node_type"]
            if kind in {"article", "paragraph", "annex", "annex_section", "point", "subpoint", "subparagraph"}:
                first = next(iter(children[parent["node_id"]]), None)
                lead = first if first and first["node_type"] == "text_block" and first != node and (
                    first["source_order"] < node["source_order"] and first["source_file"] == node["source_file"]
                ) else parent
                lead_text = next((s["text"] for s in own(lead) if s["text"].strip() != lead["number"]), None)
                yield dict(node_id=parent["node_id"], node_type=kind, number=parent["number"],
                           title=parent["title"], lead_node_id=lead["node_id"] if lead_text else None,
                           lead_text=lead_text)
            parent = by_id.get(parent["parent_node_id"])

    def emit(node, path, text, raw, selected, group, retrievable, strategy=None):
        chunk = {key: node[key] for key in (*sorted(ADDRESS), "document_id", "language", "celex",
                 "document_version", "source_file", "source_url", "source_xml_locator", "raw_file_hash")}
        chunk.update(chunk_id=stable_id(node["document_id"], path, SCHEMA_VERSION),
                     chunk_schema_version=SCHEMA_VERSION, structure_path=path,
                     source_node_id=node["node_id"], title=node["title"], unit_type=node["node_type"],
                     text=text, raw_text=raw, source_segment_ids=[s["segment_id"] for s in selected],
                     context=list(reversed(list(lineage(node)))), included_context_segment_ids=[],
                     retrievable=retrievable,
                     parent_chunk_id=group["chunk_id"] if group else None, chunk_index=0, chunk_count=1,
                     split_reason=("annex_hierarchy" if strategy == "annex_structure" else "character_soft_limit")
                     if strategy else None, split_strategy=strategy)
        chunks.append(chunk)
        return chunk

    def unit(node, group=None, inherited_strategy=None, annex_container=False):
        if not node["rendered_text"].strip():
            return []
        kind = node["node_type"]
        kids = children[node["node_id"]]
        candidates.append(len(node["rendered_text"]))
        split = []
        strategy = None
        if annex_container:
            split = [child for child in kids if child["node_type"] not in SUPPLEMENTARY]
            strategy = "annex_structure"
        elif kind not in ATOMIC and len(node["rendered_text"]) > soft:
            split = [child for child in kids if child["node_type"] in SPLIT_CHILDREN]
            if len(split) == 1 and not own(node) and len(split[0]["rendered_text"]) == len(node["rendered_text"]):
                # A transparent Alinea can expose the next useful boundaries.
                if not any(child["node_type"] in SPLIT_CHILDREN for child in children[split[0]["node_id"]]):
                    split = []
            strategy = "legal_children"
        selected = list(segments(node))
        path = node["structure_path"]
        if not split:
            return [emit(node, path, node["rendered_text"], node["raw_text"], selected,
                         group, True, inherited_strategy)]
        parent = emit(node, path, "", "", [], group, False, inherited_strategy or strategy)
        contained = {s["segment_id"] for child in split for s in segments(child)}
        rest = [s for s in selected if s["segment_id"] not in contained]
        ordered = [(child["source_order"], child, None) for child in split]
        ordered.extend((segment["source_order"], None, segment) for segment in rest)
        siblings, pending, prefix = [], [], []
        def flush():
            if pending:
                siblings.append(emit(node, path + f"/fragment:{len(siblings) + 1}",
                                     "\n\n".join(s["text"] for s in pending if s["text"]),
                                     "".join(s["raw_text"] for s in pending), pending, parent, True, strategy))
                pending.clear()
        for _, child, segment in sorted(ordered, key=lambda entry: entry[0]):
            if child is None:
                pending.append(segment)
                continue
            label_only = kind == "paragraph" and "".join(s["raw_text"] for s in pending).strip() == node["number"]
            heading_only = strategy == "annex_structure" and all(s["type"] == "heading" for s in pending)
            if pending and not siblings and (label_only or heading_only):
                prefix.extend(pending)
                pending.clear()
            else:
                flush()
            nested_annex = strategy == "annex_structure" and (
                child["node_type"] == "annex_section"
                or any(c["node_type"] in {"point", "annex_section", "table"} for c in children[child["node_id"]])
                and child["node_type"] in {"text_block", "unknown"}
            )
            first = len(chunks)
            siblings.extend(unit(child, parent, strategy, nested_annex))
            if prefix:
                leaf = next((c for c in chunks[first:] if c["retrievable"]), None)
                if leaf:
                    ids = [s["segment_id"] for s in prefix]
                    leaf["text"] = "\n\n".join(s["text"] for s in prefix) + "\n\n" + leaf["text"]
                    leaf["raw_text"] = "".join(s["raw_text"] for s in prefix) + leaf["raw_text"]
                    leaf["source_segment_ids"][:0] = ids
                    leaf["included_context_segment_ids"][:0] = ids
                else:
                    pending[:0] = prefix
                prefix.clear()
        flush()
        for index, sibling in enumerate(siblings):
            sibling.update(chunk_index=index, chunk_count=len(siblings))
        return [parent]

    expected = set()
    def root_unit(node, **kwargs):
        expected.update(s["segment_id"] for s in segments(node))
        return unit(node, **kwargs)

    for node in nodes:
        kind = node["node_type"]
        parent = by_id.get(node["parent_node_id"], {})
        owner = parent.get("node_type")
        if (kind == "paragraph" and owner == "article" or kind in {"definition", "recital"}) and not node["annex"]:
            root_unit(node)
        elif kind == "text_block" and owner == "article":
            root_unit(node)
        elif kind == "subparagraph" and owner == "article":
            definitions = [n for n in children[node["node_id"]] if n["node_type"] == "definition"]
            if not definitions:
                root_unit(node)
            else:
                for child in children[node["node_id"]]:
                    if child["node_type"] != "definition":
                        root_unit(child)
        elif kind == "annex":
            root_unit(node, annex_container=True)

    for chunk in chunks:
        if chunk["retrievable"] and len(chunk["text"]) > hard:
            issues.append(dict(document_id=chunk["document_id"], node_id=chunk["source_node_id"],
                               chunk_id=chunk["chunk_id"], kind="over_hard_limit", locator=chunk["source_xml_locator"],
                               source_file=chunk["source_file"],
                               detail=f"{len(chunk['text'])} characters in {chunk['unit_type']}"))
    represented = [sid for c in chunks if c["retrievable"] for sid in c["source_segment_ids"]]
    if len(represented) != len(set(represented)):
        dup = next(s for s, count in Counter(represented).items() if count > 1)
        raise ValueError([c["structure_path"] for c in chunks if dup in c["source_segment_ids"]])
    if set(represented) != expected:
        raise ValueError(f"Retrieval segment coverage mismatch: {len(expected - set(represented))} missing")
    return chunks, issues, candidates
