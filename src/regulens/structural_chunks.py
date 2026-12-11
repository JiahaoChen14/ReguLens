"""An independent retrieval view over frozen FORMEX segments and atomic evidence."""
from collections import defaultdict
from dataclasses import dataclass, replace
from functools import lru_cache
import hashlib
import json
from xml.etree import ElementTree

from .knowledge_build import ROOT
from .retrieval_data import IndexStateError, contextual_text, hash_file, payload

CHUNKER_VERSION = "1"
SOURCE_OFFSET_FORMAT = "formex-itertext-v1"


@lru_cache(maxsize=4)
def tokenizer_at(path):
    from tokenizers import Tokenizer

    tokenizer = Tokenizer.from_file(str(path / "tokenizer.json"))
    tokenizer.no_truncation()
    tokenizer.no_padding()
    return tokenizer


def token_count(tokenizer, text):
    return len(tokenizer.encode(text, add_special_tokens=False).ids)


def _unit_path(chunk):
    pieces = chunk["structure_path"].split("/")
    for field in ("recital", "paragraph" if chunk["article"] else "point",
                  "annex_section", "article", "annex"):
        if index := next((i + 1 for i, piece in enumerate(pieces) if piece.startswith(field + ":")), None):
            if field == "article" and len(pieces) > index:
                index += 1  # unnumbered alinea, definition or text block
            return "/".join(pieces[:index])
    raise IndexStateError(f"No legal unit for {chunk['chunk_id']}")


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _source_spans(nodes, required, root_dir):
    files = defaultdict(list)
    for node in nodes:
        for segment in node["text_segments"]:
            if segment["segment_id"] in required:
                files[node["source_file"], node["raw_file_hash"]].append(segment)
    coordinates = {}
    for (source_file, digest), segments in files.items():
        path = root_dir / source_file
        if hash_file(path) != digest:
            raise IndexStateError(f"FORMEX source checksum differs from the snapshot: {source_file}")
        root = ElementTree.parse(path).getroot()
        raw = "".join(root.itertext())
        offsets = []
        position = 0

        def visit(element):
            # Match the boundary, marker, text and tail event ordering in parse_document.
            nonlocal position
            offsets.extend([position] * 3)
            position += len(element.text or "")
            for child in element:
                visit(child)
                offsets.append(position)
                position += len(child.tail or "")

        visit(root)
        for segment in segments:
            start = offsets[segment["source_order"]]
            end = start + len(segment["raw_text"])
            if raw[start:end] != segment["raw_text"]:
                raise IndexStateError(f"FORMEX text differs at {source_file}#{segment['source_order']}")
            coordinates[segment["segment_id"]] = (start, end, segment)
    return coordinates


def make_structural_chunks(atoms, nodes, count_tokens, max_tokens, root_dir=ROOT):
    atoms = list(atoms)
    by_path = {(node["document_id"], node["structure_path"]): node for node in nodes}
    coordinates = _source_spans(nodes, {sid for atom in atoms for sid in atom["source_segment_ids"]}, root_dir)

    groups = defaultdict(list)
    for atom in atoms:
        groups[atom["document_id"], _unit_path(atom), atom["source_file"]].append(atom)

    chunks = []
    for (document, path, source_file), members in groups.items():
        node = by_path[document, path]
        members.sort(key=lambda atom: coordinates[atom["source_segment_ids"][0]][2]["source_order"])
        article_path = path.split("/article:")
        owner = node
        if len(article_path) == 2:
            owner = by_path[document, article_path[0] + "/article:" + article_path[1].split("/")[0]]
        title = node.get("title") or owner.get("title")
        base = {key: node[key] for key in ("document_id", "celex", "document_version", "language",
                                          "article", "paragraph", "point", "subpoint", "annex",
                                          "recital", "chapter", "section", "definition", "source_url",
                                          "source_xml_locator", "raw_file_hash")}
        base.update(structure_path=path, source_file=source_file, source_node_id=node["node_id"],
                    unit_type=node["node_type"], title=title, context=[], retrievable=True,
                    chunker_version=CHUNKER_VERSION, source_offset_format=SOURCE_OFFSET_FORMAT,
                    parent_chunk_id=None)

        def body(rows):
            return "\n\n".join(atom["text"] for atom in rows)

        def fits(rows):
            return count_tokens(contextual_text(dict(base, text=body(rows)))) <= max_tokens

        first_point = next((i for i, atom in enumerate(members)
                            if any(part.startswith(("point:", "subpoint:"))
                                   for part in atom["structure_path"][len(path):].split("/"))), 0)
        preamble = members[:first_point]
        lead = preamble if preamble and preamble[-1]["text"].rstrip().endswith(":") else []
        packed = []
        pending = []
        for atom in members:
            if pending and not fits([*pending, atom]):
                packed.append(pending)
                pending = lead.copy() if lead and atom not in lead and fits([*lead, atom]) else []
            pending.append(atom)
        if pending:
            packed.append(pending)

        for index, rows in enumerate(packed):
            atomic_ids = [atom["chunk_id"] for atom in rows]
            segment_ids = [sid for atom in rows for sid in atom["source_segment_ids"]]
            spans = []
            raw = []
            for sid in segment_ids:
                start, end, segment = coordinates[sid]
                raw.append(segment["raw_text"])
                spans.append(dict(segment_id=sid, start=start, end=end, source_order=segment["source_order"],
                                  xml_locations=segment["xml_locations"]))
            raw_text = "".join(raw)
            point = {row["point"] for row in rows}
            subpoint = {row["subpoint"] for row in rows}
            chunks.append(payload(dict(
                base, chunk_id="struct-" + _sha(json.dumps([CHUNKER_VERSION, document, path, atomic_ids])),
                text=body(rows), raw_text=raw_text, source_hash=_sha(raw_text), source_spans=spans,
                source_start=min(s["start"] for s in spans), source_end=max(s["end"] for s in spans),
                source_segment_ids=segment_ids, atomic_chunk_ids=atomic_ids,
                atomic_structure_paths=[atom["structure_path"] for atom in rows],
                point=next(iter(point)) if len(point) == 1 else base["point"],
                subpoint=next(iter(subpoint)) if len(subpoint) == 1 else base["subpoint"],
                chunk_index=index, chunk_count=len(packed), included_context_segment_ids=[],
            )))
    return sorted(chunks, key=lambda chunk: chunk["chunk_id"])


def structural_index_config(config):
    return replace(config, collection=config.collection + "_structural")


@dataclass(frozen=True)
class StructuralCorpus:
    atomic: object
    config: object

    @property
    def path(self):
        return self.atomic.path

    @property
    def budget(self):
        return min(self.config.structural.max_tokens, self.config.embedding.max_length - 2,
                   self.config.reranker.max_length - 128)

    @property
    def identity(self):
        return {**self.atomic.identity, "chunker_version": CHUNKER_VERSION, "max_tokens": self.budget,
                "source_offset_format": SOURCE_OFFSET_FORMAT,
                "nodes_sha256": hash_file(self.path / "legal_nodes.jsonl"),
                "tokenizer_sha256": hash_file(self.config.embedding.path / "tokenizer.json")}

    def chunks(self):
        if self.budget < 1:
            raise IndexStateError("Model limits leave no structural passage budget")
        with (self.path / "legal_nodes.jsonl").open(encoding="utf-8") as stream:
            nodes = [node for line in stream if (node := json.loads(line))["language"] == "en"]
        tokenizer = tokenizer_at(self.config.embedding.path)
        return make_structural_chunks(self.atomic.chunks(), nodes,
                                      lambda body: token_count(tokenizer, body), self.budget)
