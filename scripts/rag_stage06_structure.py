"""Build independent local Qdrant collections and BM25 indexes for each text view."""

from collections import defaultdict
from contextlib import closing
import json
from time import perf_counter

from qdrant_client import QdrantClient, models
from rag_stage06 import CFG, K, OUT, h, ids, write_row
from regulens.bm25 import BM25Index, tokenize
from regulens.dense import Embedder
from regulens.knowledge import active_snapshot
from regulens.retrieval_data import Corpus, hash_file, point_id, write_json
from regulens.retrieval_experiments import fuse_lists, lexical_data, structure_text, neighbors
from regulens.retrieval_models import CudaModels


def main():
    cfg = h.load_retrieval_config()
    baseline = [json.loads(l) for l in (OUT / "baseline.jsonl").read_text(encoding="utf8").splitlines()]
    if len(baseline) != 26 or not all(all(r["matches"].values()) for r in baseline):
        raise ValueError("Baseline gate failed")
    snapshot = active_snapshot(OUT / "corpus")
    corpus = Corpus(snapshot, hash_file(snapshot / "chunks.jsonl"))
    current = {c["chunk_id"]: c for c in Corpus.active().chunks()}
    chunks = corpus.chunks()
    by_id = {c["chunk_id"]: c for c in chunks}
    if by_id.keys() != current.keys():
        raise ValueError("Snapshot chunk IDs changed")
    changed = []
    for cid, c in by_id.items():
        for key in (
            "raw_text",
            "source_xml_locator",
            "raw_file_hash",
            "structure_path",
            "source_segment_ids",
        ):
            if c[key] != current[cid][key]:
                raise ValueError(f"Source mapping drift: {cid} {key}")
        if c["text"] != current[cid]["text"]:
            changed.append(
                dict(id=cid, before=current[cid]["text"], after=c["text"], locator=c["source_xml_locator"])
            )
    all_chunks = [json.loads(l) for l in (snapshot / "chunks.jsonl").read_text(encoding="utf8").splitlines()]
    all_ids = {r["chunk_id"] for r in all_chunks}
    nodes = {
        r["node_id"]: r
        for l in (snapshot / "legal_nodes.jsonl").read_text(encoding="utf8").splitlines()
        if (r := json.loads(l))
    }
    sections = {n["node_id"] for n in nodes.values() if n["node_type"] == "section"}
    covered, titles = set(), {}
    siblings = defaultdict(list)
    for c in chunks:
        path = []
        node = nodes[c["source_node_id"]]
        while node:
            if node["node_id"] in sections:
                covered.add(node["node_id"])
            if node["node_type"] in {"chapter", "section"} and node["title"]:
                path.insert(0, node["title"])
            node = nodes.get(node["parent_node_id"])
        titles[c["chunk_id"]] = "\n".join(path)
        siblings[c["parent_chunk_id"]].append(c)
    for group in siblings.values():
        group.sort(key=lambda c: (c["chunk_index"], c["chunk_id"]))
    children = [c for c in chunks if c["parent_chunk_id"]]
    segments = {s["segment_id"] for n in nodes.values() for s in n["text_segments"]}
    stats = {
        "changed": changed,
        "chunk_count": len(chunks),
        "mean_chars": sum(len(c["text"]) for c in chunks) / len(chunks),
        "parent_mapping": [sum(c["parent_chunk_id"] in all_ids for c in children), len(children)],
        "section_coverage": [len(covered), len(sections)],
        "mapped_whole_segments": [
            sum(
                bool(c["source_segment_ids"]) and set(c["source_segment_ids"]).issubset(segments)
                for c in chunks
            ),
            len(chunks),
        ],
    }
    write_json(OUT / "structure_quality.json", stats)
    local = OUT / "structure_indexes"
    local.mkdir(exist_ok=True)
    runtime = CudaModels()
    encoder = Embedder(runtime, cfg.embedding)
    build = {}
    with closing(QdrantClient(path=str(local / "qdrant"))) as client, (OUT / "structure.jsonl").open(
        "x", encoding="utf8"
    ) as f:
        for view in ["historical", *CFG["structure"]]:
            items = list(current.values()) if view == "historical" else chunks

            def render(c):
                if view in {"original", "historical"}:
                    return structure_text(c, "original")
                prefix = titles[c["chunk_id"]]
                return (prefix + "\n" if prefix else "") + structure_text(c, view)

            started = perf_counter()
            texts = [render(c) for c in items]
            vectors = encoder.encode(texts)
            client.create_collection(
                view,
                vectors_config=models.VectorParams(size=len(vectors[0]), distance=models.Distance.COSINE),
            )
            client.upload_points(
                view,
                [
                    models.PointStruct(
                        id=point_id(c["chunk_id"]), vector=v, payload={"chunk_id": c["chunk_id"]}
                    )
                    for c, v in zip(items, vectors, strict=True)
                ],
            )
            dense_s = perf_counter() - started
            started = perf_counter()
            data = lexical_data(items, tokenize, render)
            bm = BM25Index(data)
            write_json(local / (view + ".json"), data)
            build[view] = dict(
                dense_seconds=dense_s,
                bm25_seconds=perf_counter() - started,
                body_suffix_matches=sum(t.endswith(c["text"]) for c, t in zip(items, texts)),
                points=len(items),
            )
            write_json(OUT / "structure_build.json", build)
            for c in baseline:
                q = c["args"]
                started = perf_counter()
                (vec,) = encoder.encode([q["query"]])
                dense = [
                    p.payload["chunk_id"]
                    for p in client.query_points(view, query=vec, limit=CFG["candidate_k"]).points
                ]
                sparse = ids([r for r, _ in bm.search(q["sparse_query"], CFG["candidate_k"], {})])
                seq = fuse_lists([dense, sparse], [1, 1])
                write_row(
                    f,
                    c,
                    "structure_" + view,
                    seq,
                    seq,
                    dense=dense,
                    bm25=sparse,
                    latency_ms=(perf_counter() - started) * 1000,
                )
                if view == "original":
                    parents = {}
                    for cid in seq[:K]:
                        parent = next((r for r in reversed(by_id[cid]["context"]) if r["lead_text"]), None)
                        if parent:
                            parents[cid] = dict(
                                node_id=parent["lead_node_id"], text=parent["lead_text"][:360]
                            )
                    write_row(f, c, "parent_context", seq, seq, context=parents)
                    expanded, extra = neighbors(seq, by_id, siblings, K)
                    write_row(
                        f,
                        c,
                        "neighbor_context",
                        list(dict.fromkeys(seq + expanded)),
                        expanded,
                        context=extra,
                        premerge=seq[:K],
                    )
            f.flush()
    runtime.close()


if __name__ == "__main__":
    main()
