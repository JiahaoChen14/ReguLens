"""Stage 04 orchestration over the unchanged Stage 03 Retriever and Stage 02 snapshot."""
from collections import Counter, defaultdict
from itertools import zip_longest
import json
import re

from .agent_schema import Location, SubQuery
from .knowledge import get_chunk
from .legal_structure import annex_key
from .retrieval_data import payload


ARTICLE = re.compile(r"\bArticles?\s+(\d+[a-z]?)(?:\s*\(\s*(\d+[a-z]?)\s*\))?|第\s*(\d+[a-z]?)\s*条(?:\s*第\s*(\d+[a-z]?)\s*款)?", re.I)
PARAGRAPH = re.compile(r"\bParagraphs?\s+(\d+[a-z]?)|第\s*(\d+[a-z]?)\s*款", re.I)
ANNEX = re.compile(r"\bAnnex(?:es)?\s+([IVXLCDM]+|\d+)\b|附件\s*([IVXLCDM]+|\d+)", re.I)
SPLIT = re.compile(r"[;；?？]\s*|\band\s+(?=(?:what|when|who|how|which|whether|under what)\b)|[，,]\s*(?:以及|并且|另外)", re.I)
FOLLOW_UP = re.compile(r"(?:what|when|who|how|which|whether|under what)\b|.*(?:什么|哪些|如何|是否|何时|义务|条件)", re.I)


def explicit_locations(question):
    locations = []
    attached = []
    for match in ARTICLE.finditer(question):
        en, en_para, zh, zh_para = match.groups()
        article = (en or zh).lower()
        locations.append(Location(kind="article", number=article))
        if en_para or zh_para:
            locations.append(Location(kind="paragraph", number=(en_para or zh_para).lower(), article=article))
            attached.append(match.span())
    for match in PARAGRAPH.finditer(question):
        if not any(start <= match.start() < end for start, end in attached):
            locations.append(Location(kind="paragraph", number=(match[1] or match[2]).lower()))
    for match in ANNEX.finditer(question):
        locations.append(Location(kind="annex", number=annex_key(match[1] or match[2])))
    return list({(r.kind, r.article, r.number): r.model_dump() for r in locations}.values())


def matches_location(chunk, location):
    return (chunk.get(location["kind"]) == location["number"]
            and (location["article"] is None or chunk.get("article") == location["article"]))


def rule_plan(question, limit):
    """Split explicit follow-up objectives and provision comparisons without model calls."""
    pieces = [part.strip() for part in SPLIT.split(question) if part.strip()]
    if len(pieces) < 2 or not all(FOLLOW_UP.match(part) for part in pieces[1:]):
        provisions = [r for r in explicit_locations(question) if r["kind"] in {"article", "annex"}]
        compare = re.search(r"\b(compare|difference|distinguish)\b|比较|区别|对比", question, re.I)
        pieces = ([f"{question} ({r['kind'].title()} {r['number']})" for r in provisions]
                  if compare and len(provisions) > 1 else [question])
    return [SubQuery(subquery_id=f"q{i}", question=part, purpose=part, dependencies=[],
                     expected_evidence=part, dense_query=part if part == question else f"{part}\n{question}",
                     sparse_query=part, rerank_query=part if part == question else f"{part}\n{question}")
            for i, part in enumerate(pieces[:limit], 1)]


def query_signature(args):
    return tuple(" ".join(args[key].split()).casefold() for key in ("dense_query", "sparse_query", "rerank_query"))


def round_robin(batches, expansions, *, article_cap, top_k):
    """Round-robin by objective, with each objective's newest results taking precedence."""
    by_objective = defaultdict(list)
    sources = defaultdict(list)
    for batch in batches:
        subquery_id = batch["subquery_id"]
        by_objective[subquery_id].insert(0, batch["hits"])
        for row in batch["hits"]:
            sources[row["chunk_id"]].append({"subquery_id": subquery_id, "round": batch["round"],
                                              "rank": row["rank"], "kind": "retrieval"})
    for edge in expansions:
        subquery_id = edge["subquery_id"]
        chunk = edge["chunk"]
        sources[chunk["chunk_id"]].append({"subquery_id": subquery_id, "kind": "cross_reference",
                                           "reference_id": edge["reference_id"],
                                           "source_chunk_id": edge["source_chunk_id"]})
    streams = []
    for subquery_id, rankings in by_objective.items():
        extra = [edge["chunk"] for edge in expansions if edge["subquery_id"] == subquery_id]
        if extra:
            rankings.insert(1, extra)
        streams.append([row for group in zip_longest(*rankings) for row in group if row is not None])
    merged, seen, counts = [], set(), Counter()
    for group in zip_longest(*streams):
        for row in group:
            if row is None or row["chunk_id"] in seen:
                continue
            seen.add(row["chunk_id"])
            bucket = (row["celex"], row["document_version"], row["article"])
            if row["article"] and article_cap is not None and counts[bucket] >= article_cap:
                continue
            counts[bucket] += 1
            merged.append({**row, "merged_rank": len(merged) + 1, "retrieval_sources": sources[row["chunk_id"]]})
            if len(merged) == top_k:
                return merged
    return merged


class SnapshotEvidence:
    """Resolve only Stage 02 internal edges in the exact pinned snapshot."""

    def __init__(self, snapshot):
        self.snapshot = snapshot
        self.references = defaultdict(list)
        self.targets = defaultdict(list)
        self.locations = set()
        self.nodes = {row["node_id"]: row for row in self._rows("legal_nodes")}
        segments = {seg["segment_id"]: node_id for node_id, node in self.nodes.items()
                    for seg in node["text_segments"]}
        for chunk in self._rows("chunks"):
            if not chunk["retrievable"] or chunk["language"] != "en":
                continue
            for kind in ("article", "paragraph", "annex"):
                if chunk[kind]:
                    self.locations.add((kind, chunk[kind], None))
            if chunk["paragraph"] and chunk["article"]:
                self.locations.add(("paragraph", chunk["paragraph"], chunk["article"]))
            node_ids = {chunk["source_node_id"], *(segments.get(s) for s in chunk["source_segment_ids"])}
            targets = set()
            for node_id in node_ids:
                while node_id and node_id not in targets:
                    targets.add(node_id)
                    node_id = self.nodes[node_id]["parent_node_id"]
            for node_id in targets:
                self.targets[node_id].append(chunk)
        for row in self._rows("legal_references"):
            if row["resolution_status"] == "resolved" and row["reference_type"] == "internal":
                self.references[row["source_segment_id"]].append(row)

    def _rows(self, name):
        with (self.snapshot / f"{name}.jsonl").open(encoding="utf-8") as stream:
            return [json.loads(line) for line in stream if line.strip()]

    def get_chunk(self, chunk_id):
        return get_chunk(self.snapshot, chunk_id)

    def has_location(self, location):
        return (location["kind"], location["number"], location["article"]) in self.locations

    def expand(self, sources, subquery_id, previous, *, max_chunks, max_depth, per_reference):
        if max_chunks <= 0:
            return []
        prior = [edge for edge in previous if edge["subquery_id"] == subquery_id]
        added = {edge["chunk"]["chunk_id"] for edge in prior}
        seen = {row["chunk_id"] for row in sources} | added
        frontier = [(row, 0) for row in sources if row["chunk_id"] not in added]
        frontier.extend((edge["chunk"], edge["depth"]) for edge in prior)
        counts = Counter((edge["source_chunk_id"], edge["reference_id"]) for edge in prior)
        edges = []
        for source, depth in frontier:
            if depth >= max_depth:
                continue
            for segment in source["source_segment_ids"]:
                for ref in self.references[segment]:
                    key = (source["chunk_id"], ref["reference_id"])
                    for chunk in self.targets[ref["target_node_id"]]:
                        if counts[key] >= per_reference:
                            break
                        if chunk["chunk_id"] in seen or chunk["document_id"] != ref["target_document_id"]:
                            continue
                        seen.add(chunk["chunk_id"])
                        packed = payload(chunk)
                        edges.append({"subquery_id": subquery_id, "source_chunk_id": source["chunk_id"],
                                      "reference_id": ref["reference_id"], "source_node_id": ref["source_node_id"],
                                      "target_node_id": ref["target_node_id"], "target_path": ref["target_structure_path"],
                                      "reference_text": ref["reference_text"], "depth": depth + 1, "chunk": packed})
                        frontier.append((packed, depth + 1))
                        counts[key] += 1
                        if len(edges) >= max_chunks:
                            return edges
        return edges
