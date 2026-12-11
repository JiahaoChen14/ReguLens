"""Build, verify and query the Stage 03 retriever from the project directory."""
import argparse
import json
from pathlib import Path
import sys
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from regulens.bm25 import BM25Index, build_bm25
from regulens.dense import DenseIndex, Embedder, VectorStoreError, build_dense
from regulens.retrieval import MODES, Retriever
from regulens.retrieval_config import load_retrieval_config
from regulens.retrieval_data import Corpus, IndexStateError
from regulens.retrieval_models import CudaModels, ModelInferenceError
from regulens.structural_chunks import StructuralCorpus, structural_index_config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path)
    commands = parser.add_subparsers(dest="command", required=True)
    build = commands.add_parser("build")
    build.add_argument("--only", choices=("dense", "bm25"))
    build.add_argument("--structural", action="store_true")
    commands.add_parser("verify").add_argument("--structural", action="store_true")
    search = commands.add_parser("search")
    search.add_argument("query", nargs="?")
    for role in ("dense", "sparse", "rerank"):
        search.add_argument(f"--{role}-query")
    search.add_argument("--mode", choices=MODES, default="hybrid_rerank")
    search.add_argument("--top-k", type=int)
    search.add_argument("--article")
    search.add_argument("--metadata", type=json.loads)
    args = parser.parse_args()
    try:
        config = load_retrieval_config(args.config)
        if args.command == "search":
            metrics = {}
            with Retriever(config) as retriever:
                results = retriever.retrieve(
                    args.query, dense_query=args.dense_query, sparse_query=args.sparse_query,
                    rerank_query=args.rerank_query, retrieval_mode=args.mode, top_k=args.top_k,
                    article_filter=args.article, metadata_filter=args.metadata, metrics=metrics,
                )
            output = {"metrics": metrics, "results": results}
        else:
            corpus = Corpus.active()
            if args.structural:
                corpus = StructuralCorpus(corpus, config)
                config = structural_index_config(config)
            chunks = corpus.chunks()
            output = {"corpus": corpus.identity, "chunk_count": len(chunks)}
            models = CudaModels()
            embedder = Embedder(models, config.embedding)
            try:
                if args.command == "build":
                    if args.only != "dense":
                        start = perf_counter()
                        path, reused = build_bm25(config, corpus, chunks)
                        output["bm25"] = {"path": str(path), "reused": reused,
                                          "total_ms": (perf_counter() - start) * 1000}
                    if args.only != "bm25":
                        manifest, metrics = build_dense(config, corpus, chunks, embedder)
                        output["dense"] = {"manifest": manifest, "metrics": metrics}
                else:
                    index = BM25Index.load(config, corpus)
                    if index.payloads != {chunk["chunk_id"]: chunk for chunk in chunks}:
                        raise IndexStateError("BM25 payloads differ from the active knowledge base")
                    dense = DenseIndex(config, corpus, embedder)
                    try:
                        dense.verify(chunks)
                        output.update(bm25="verified", dense="verified", manifest=dense.manifest)
                    finally:
                        dense.close()
            finally:
                models.close()
        sys.stdout.reconfigure(encoding="utf-8")
        print(json.dumps(output, ensure_ascii=False, indent=2))
    except (IndexStateError, VectorStoreError, ModelInferenceError, OSError, ValueError) as exc:
        parser.exit(1, f"{type(exc).__name__}: {exc}\n")


if __name__ == "__main__":
    main()
