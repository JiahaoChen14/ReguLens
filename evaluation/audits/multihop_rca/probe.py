"""Read existing indexes, replay focused queries, and save independent audit evidence."""
import argparse
from contextlib import closing
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import sys

from qdrant_client import QdrantClient, models as qm

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
from regulens.bm25 import BM25Index, tokenize, index_path
from regulens.dense import Embedder, _check_schema, _verify_points
from regulens.reranker import Reranker
from regulens.retrieval_config import load_retrieval_config
from regulens.retrieval_data import Corpus, contextual_text, hash_file
from regulens.retrieval_models import CudaModels, model_revision
from regulens.rrf import fuse

HERE = Path(__file__).parent
ROUND = ROOT / "evaluation/runs/retriever_round1/measured"
BILINGUAL = ROOT / "data/evaluation/external/eu_ai_act_qa_bilingual"

# English is shared by both tracks. Coordinates absent from the original
# question are excluded. The vocabulary is informed by the audited evidence.
FOCUSED = {
    "m01": ["Is medical use of patient emotion recognition prohibited under the AI Act?",
            "Must hospital deployers inform patients exposed to emotion recognition?"],
    "m03": ["What training compute threshold creates a presumption of systemic risk for a GPAI model trained with 10^26 floating point operations?",
            "Does the Article 53(2) open-source technical documentation exemption apply to a GPAI model with systemic risk?"],
    "m05": ["How does Article 5 restrict real-time remote biometric identification in publicly accessible spaces for law enforcement?",
            "Are remote biometric identification systems classified as high-risk AI systems?"],
    "m06": ["Are AI systems used to analyse and filter job applications high-risk under the Annex III listing rule?",
            "What maximum administrative fine applies for a provider's non-compliance with obligations under Article 16?"],
    "m11": ["What must providers of AI intended to interact directly with natural persons tell chatbot users?",
            "What maximum administrative fine applies to non-compliance with transparency obligations to users of AI systems such as chatbots?"],
    "m12": ["Which prohibited practices are introduced by Article 5(1), including generation of non-consensual intimate content and child sexual abuse material?",
            "From which dates do the AI Act prohibited practices apply, including exceptions to the general date for prohibitions?",
            "What is the administrative fine for non-compliance with the prohibition of AI practices in Article 5?"],
    "m13": ["Does the AI Act apply to a third-country GPAI model provider placing the model on the Union market?",
            "What technical documentation must a GPAI provider keep for authorities?",
            "What documentation must a GPAI provider maintain for downstream providers integrating its model?"],
    "a04": ["What AI Act provision prohibits generation of non-consensual intimate images of identifiable people?",
            "When does the specific prohibition on generating non-consensual intimate content apply under the dates of application?"],
    "a11": ["When do high-risk requirements start to apply to Annex III recruitment systems?",
            "May small mid-cap enterprises provide Annex IV technical documentation in simplified form?"],
    "x71": ["What AI Act provision prohibits AI systems generating child sexual abuse material?",
            "When does the specific prohibition on generating child sexual abuse material apply under the dates of application?"],
    "x74": ["What training compute threshold creates a presumption of systemic risk for a model trained with 3 x 10^25 floating point operations?",
            "How soon must a GPAI model provider notify the Commission once systemic risk criteria are met?"],
    "x76": ["Is AI used to analyse and filter job applications high-risk?",
            "Which workers and representatives must an employer inform before using high-risk AI in the workplace?"],
    "x77": ["What documentation obligations are waived for an open-source GPAI model without systemic risk?",
            "Must the provider of an open-source GPAI model without systemic risk appoint an authorised representative?"],
}

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def save(name, value):
    (HERE / name).write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")

def describe(hits):
    return [[c["chunk_id"], score] for c, score in hits]

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--qdrant", help="URL for isolated copy of the persisted Qdrant storage")
    args = parser.parse_args()
    cfg = load_retrieval_config()
    corpus = Corpus.active()
    chunks = corpus.chunks()
    by_id = {c["chunk_id"]: c for c in chunks}
    bm25 = BM25Index.load(cfg, corpus)
    expected = {}
    for cid, c in by_id.items():
        for term, count in Counter(tokenize(contextual_text(c))).items():
            expected.setdefault(term, {})[cid] = count
    cases = [c for c in read(ROUND / "cases.json") if c["query_type"] == "multi_hop"]
    mapping = read(BILINGUAL / "gold_mapping.json")
    mapped_refs = [r for c in mapping["cases"] if c["status"] == "mapped" for r in c["references"]]
    mapped_ids = {c["chunk_id"] for r in mapped_refs for c in r["chunks"]}
    metrics = {
        "corpus": corpus.identity, "chunks": len(chunks),
        "mapped_ids_all": len(mapped_ids), "mapping_corpus_matches": mapping["corpus"] == corpus.identity,
        "missing_mapped_ids": sorted(mapped_ids - by_id.keys()),
        "bm25_hash": hash_file(index_path(cfg, corpus)),
        "bm25_payloads_equal": bm25.payloads == by_id,
        "bm25_postings_equal": bm25.postings == expected,
        "bm25_lengths_equal": bm25.lengths == {k: len(tokenize(contextual_text(v))) for k, v in by_id.items()},
        "qdrant": "unknown",
    }
    manifest = read(ROUND / "manifest.json")
    assert all(hash_file(ROUND / f) == sha for f, sha in manifest["output_sha256"].items())
    assert all(hash_file(Path(f)) == sha for f, sha in manifest["input_sha256"].items())
    assert all(hash_file(corpus.path / f) == sha for f, sha in manifest["knowledge_files_sha256"].items())
    metrics["historical_hashes_verified"] = True
    result = []
    for c in cases:
        row = {"id": c["question_id"], "language": c["language"], "bm25": []}
        for run in c["runs"]:
            if run["candidate_k"] != 20:
                continue
            query = run["sparse_query"]
            ranked = bm25.search(query, len(chunks), {})
            assert [x[0]["chunk_id"] for x in ranked[:20]] == [x["chunk_id"] for x in run["modes"]["bm25"]["candidates"]]
            ranks = {x["chunk_id"]: [i, s] for i, (x, s) in enumerate(ranked, 1)}
            terms = sorted(set(tokenize(query)))
            row["bm25"].append({"input": run["input"], "query": query, "tokens": tokenize(query),
                                "indexed_df": {t: len(bm25.postings[t]) for t in terms if t in bm25.postings},
                                "scored_count": len(ranked),
                                "gold": {cid: {"rank_score": ranks.get(cid), "tf": {
                                    t: bm25.postings[t][cid] for t in terms if cid in bm25.postings.get(t, {})
                                }} for ids in c["gold_groups"].values() for cid in ids}})
        result.append(row)
    save("integrity.json", metrics)
    save("bm25_full.json", result)
    if not args.qdrant:
        return
    revision = manifest["retrieval"]
    loaded = CudaModels()
    embed = Embedder(loaded, cfg.embedding)
    assert embed.identity == manifest["dense_manifest"]["embedding"]
    assert model_revision(cfg.reranker.path, "model.safetensors") == revision["reranker"]["revision_sha256"]
    dense_manifest = read(cfg.manifest)
    assert dense_manifest == manifest["dense_manifest"]
    with closing(QdrantClient(url=args.qdrant, timeout=60, trust_env=False, check_compatibility=False)) as client:
        _check_schema(client, dense_manifest)
        _verify_points(client, dense_manifest, chunks)
        metrics["qdrant"] = {"verified_points": len(chunks), "collection": dense_manifest["physical_collection"],
                             "source": "isolated copy of persisted storage"}
        save("integrity.json", metrics)
        name = dense_manifest["physical_collection"]
        prompts = list(dict.fromkeys([c["question"] for c in cases] + [q for qs in FOCUSED.values() for q in qs]))
        vectors = dict(zip(prompts, embed.encode(prompts), strict=True))
        dense = {}
        for q, vector in vectors.items():
            pts = client.query_points(name, query=vector, limit=len(chunks), with_payload=True,
                                      search_params=qm.SearchParams(exact=True)).points
            assert len(pts) == len(chunks)
            dense[q] = [(by_id[p.payload["chunk_id"]], p.score) for p in pts]
    save("dense_exact.json", [{"id": c["question_id"], "language": c["language"], "query": c["question"],
                               "ranking": describe(dense[c["question"]])} for c in cases])
    reranker = Reranker(loaded, cfg.reranker)
    focus = {}
    for qid, queries in FOCUSED.items():
        focus[qid] = []
        for query in queries:
            dr = dense[query][:20]
            br = bm25.search(query, 20, {})
            rows = reranker.rerank(query, fuse(dr, br, cfg.rrf_k))
            focus[qid].append({"query": query, "dense": describe(dr), "bm25": describe(br),
                               "ranking": [{"id": r.chunk["chunk_id"], "dense_rank": r.dense_rank,
                                            "bm25_rank": r.bm25_rank, "rrf_rank": r.rrf_rank,
                                            "reranker_score": r.reranker_score} for r in rows]})
        print("Focused queries complete:", qid, flush=True)
        save("focused_en.json", focus)
    loaded.close()

if __name__ == "__main__":
    main()

