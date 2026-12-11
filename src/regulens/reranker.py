"""Cross-Encoder reranking of the full fused candidate set."""
from .retrieval_data import contextual_text
from .retrieval_models import ModelInferenceError


QUERY_MODES = ("target_query", "global_query", "target_plus_original")


def ce_query(target, original, mode):
    if mode == "target_query":
        return target
    if mode == "global_query":
        return original
    if mode == "target_plus_original":
        return target if target == original else f"{target}\n{original}"
    raise ValueError(f"Unknown CE query mode: {mode}")


class Reranker:
    def __init__(self, models, config):
        self.models, self.config = models, config

    def rerank(self, query, candidates, metrics=None):
        if not candidates:
            return []

        def logits(_torch, output):
            if output.logits.ndim != 2 or output.logits.shape[1] != 1:
                raise ModelInferenceError("Reranker checkpoint must return one logit per query-passage pair")
            return output.logits[:, 0].float()

        pairs = [(query, contextual_text(entry.chunk)) for entry in candidates]
        scores = self.models.run(self.config, "reranker", pairs, logits, metrics)
        for entry, score in zip(candidates, scores, strict=True):
            entry.reranker_score = score
        return sorted(candidates, key=lambda entry: (-entry.reranker_score, entry.rrf_rank))
