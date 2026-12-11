"""Change only the Cross-Encoder query on recorded D replay pools."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
from regulens.retrieval_config import load_retrieval_config
from regulens.retrieval_data import Corpus
from regulens.retrieval_models import CudaModels, model_revision
from regulens.reranker import Reranker
from regulens.rrf import Candidate

HERE = Path(__file__).parent
ROUND = ROOT / "evaluation/runs/retriever_round1/measured"

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def main():
    cfg = load_retrieval_config()
    manifest = read(ROUND / "manifest.json")
    assert model_revision(cfg.reranker.path, "model.safetensors") == manifest["retrieval"]["reranker"]["revision_sha256"]
    chunks = {c["chunk_id"]: c for c in Corpus.active().chunks()}
    models = CudaModels()
    reranker = Reranker(models, cfg.reranker)
    records = []
    for case in read(ROUND / "cases.json"):
        if case["query_type"] != "multi_hop":
            continue
        calls = []
        for call in case["replay"]["calls"]:
            query = call["queries"]["rerank_query"]
            if not query.endswith("\n" + case["question"]):
                continue
            focused = query.removesuffix("\n" + case["question"])
            candidate_rows = sorted(call["reranked"]["candidates"], key=lambda r: r["rrf_rank"])
            pool = [Candidate(chunks[r["chunk_id"]], rrf_rank=r["rrf_rank"]) for r in candidate_rows]
            baseline = reranker.rerank(query, pool)
            stored = call["reranked"]["candidates"]
            same_top10 = [r.chunk["chunk_id"] for r in baseline[:10]] == [r["chunk_id"] for r in stored[:10]]
            score_delta = max(abs(r.reranker_score - s["reranker_score"])
                              for r, s in zip(baseline, stored)) if same_top10 and all(
                r.chunk["chunk_id"] == s["chunk_id"] for r, s in zip(baseline, stored)) else None
            ranks_before = {r.chunk["chunk_id"]: i for i, r in enumerate(baseline, 1)}
            ranking = reranker.rerank(focused, pool)
            ranks_after = {r.chunk["chunk_id"]: i for i, r in enumerate(ranking, 1)}
            golds = {cid for ids in case["gold_groups"].values() for cid in ids}
            calls.append({"id": call["subquery_id"], "round": call["round"],
                          "baseline_query": query, "focused_only_query": focused,
                          "top10_matches_stored": same_top10, "max_abs_logit_delta_if_full_order_matches": score_delta,
                          "baseline_top10": list(ranks_before)[:10], "focused_only_top10": list(ranks_after)[:10],
                          "gold_ranks": {cid: [ranks_before.get(cid), ranks_after.get(cid)] for cid in sorted(golds)}})
        records.append({"id": case["question_id"], "language": case["language"], "calls": calls})
    models.close()
    (HERE / "rerank_query_control.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")

if __name__ == "__main__":
    main()
