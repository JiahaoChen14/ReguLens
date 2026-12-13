"""Stage 04 orchestration over the unchanged Stage 03 Retriever and Stage 02 snapshot."""
from collections import Counter, defaultdict
from itertools import zip_longest
import json
import re

from .agent_schema import Location, SubQuery
from .knowledge import get_chunk
from .retrieval_data import payload
from .rrf import interleave
from .verifier_locations import Reference, references


SPLIT = re.compile(r"[;；?？]\s*|\band\s+(?=(?:what|when|who|how|which|whether|under what)\b)|[，,]\s*(?:以及|并且|另外)", re.I)
FOLLOW_UP = re.compile(r"(?:what|when|who|how|which|whether|under what)\b|.*(?:什么|哪些|如何|是否|何时|义务|条件)", re.I)


def explicit_locations(question):
    locations = []
    for ref in references(question):
        if ref.unresolved:
            continue
        if ref.article and not ref.instrument:
            article = Location(kind="article", number=ref.article, article=None).model_dump(exclude_unset=True)
            if article not in locations:
                locations.append(article)
        location = ref.location()
        if location["number"] and location not in locations:
            locations.append(Location(**location).model_dump(exclude_unset=True))
    return locations


def matches_location(chunk, location):
    # An unanchored paragraph can guide search but cannot prove coverage.
    kind = location["kind"]
    fields = {"article": location["article"], kind: location["number"]}
    point = location.get("point")
    if kind == "annex" and point and point.isdigit():
        fields["annex_point"] = point
        point = location.get("subpoint")
    return Reference(**fields, point=point, instrument=location.get("instrument")).matches(chunk)


def rule_plan(question, limit):
    """Split explicit follow-up objectives and provision comparisons without model calls."""
    pieces = [part.strip() for part in SPLIT.split(question) if part.strip()]
    if len(pieces) < 2 or not all(FOLLOW_UP.match(part) for part in pieces[1:]):
        provisions = [r for r in explicit_locations(question) if r["kind"] in {"article", "annex"}
                      and not r.get("instrument")]
        compare = re.search(r"\b(compare|difference|distinguish)\b|比较|区别|对比", question, re.I)
        pieces = ([f"{question} ({r['kind'].title()} {r['number']})" for r in provisions]
                  if compare and len(provisions) > 1 else [question])
    return [SubQuery(subquery_id=f"q{i}", question=part, purpose=part, dependencies=[],
                     expected_evidence=part, dense_query=part if part == question else f"{part}\n{question}",
                     sparse_query=part, rerank_query=part)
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
        streams.append(list(interleave(rankings)))
    merged, seen, counts = [], set(), Counter()
    for row in interleave(streams):
        if row["chunk_id"] in seen:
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
        self.locations = defaultdict(list)
        self.nodes = {row["node_id"]: row for row in self._rows("legal_nodes")}
        segments = {seg["segment_id"]: node_id for node_id, node in self.nodes.items()
                    for seg in node["text_segments"]}
        for chunk in self._rows("chunks"):
            if not chunk["retrievable"] or chunk["language"] != "en":
                continue
            for kind in ("article", "paragraph", "annex", "recital"):
                if chunk[kind]:
                    self.locations[kind, chunk[kind], None].append(chunk)
            if chunk.get("definition") and chunk["article"]:
                self.locations["definition", chunk["definition"], chunk["article"]].append(chunk)
            if chunk["paragraph"] and chunk["article"]:
                self.locations["paragraph", chunk["paragraph"], chunk["article"]].append(chunk)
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

    def quoted_references(self, chunk, quote):
        """Resolve explicit, complete addresses only. Never expand an edge to its children."""
        text = chunk["text"]
        if text.count(quote) != 1:
            return
        start = text.index(quote)
        for sid in chunk["source_segment_ids"]:
            for edge in self.references.get(sid, ()):
                if edge["source_chunk_id"] != chunk["chunk_id"]:
                    continue
                node = self.nodes[edge["target_node_id"]]
                if (node["document_id"] != chunk["document_id"] or
                        node["node_type"] not in {"article", "paragraph"}):
                    continue
                segment = next((s for s in self.nodes[edge["source_node_id"]]["text_segments"]
                                if s["segment_id"] == sid), None)
                raw = edge["reference_text"]
                # Stage 02 offsets address raw XML text. Rendered list labels may add whitespace.
                if not segment or segment["raw_text"][edge["start_char"]:edge["end_char"]] != raw:
                    continue
                rendered = segment["text"]
                if text.count(rendered) != 1 or rendered.count(raw) != 1 or segment["raw_text"].count(raw) != 1:
                    continue
                offset = text.index(rendered) + rendered.index(raw)
                end = offset + len(raw)
                if offset < start or end > start + len(quote) or re.match(
                        r"\s*(?:\(|,?\s*points?\b|of\s+(?:Article\s+\d|Regulation|Directive))", text[end:], re.I):
                    continue
                target = Reference(article=node["article"], paragraph=node["paragraph"])
                # The extractor also resolves singular labels with coordinated numbers
                # and parenthesized relative paragraphs missed by the general parser.
                series = re.fullmatch(r"Article\s+(\d+[a-z]?)\s+(?:or|and)\s+(\d+[a-z]?)", raw, re.I)
                relative = re.fullmatch(r"paragraphs?\s+\((\d+[a-z]?)\)", raw, re.I)
                if ((series and not target.paragraph and target.article in series.groups())
                        or (relative and target == Reference(article=chunk["article"], paragraph=relative[1]))
                        or (target in references(raw, chunk["article"], chunk["paragraph"])
                            and target in references(quote, chunk["article"], chunk["paragraph"], chunk.get("definition")))):
                    yield target, edge["reference_id"]

    def has_location(self, location):
        key = (location["kind"], location["number"], location["article"])
        return any(matches_location(chunk, location) for chunk in self.locations.get(key, ()))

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
