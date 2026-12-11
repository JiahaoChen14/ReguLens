"""Deterministic retrieval variants used by the Stage 06 controlled experiments."""

from collections import Counter, defaultdict
from functools import lru_cache
from itertools import zip_longest
import re
from time import perf_counter

from .bm25 import tokenize
from .retrieval_data import contextual_text
from .rrf import fuse


@lru_cache(maxsize=1)
def _stem():
    from snowballstemmer import stemmer

    return stemmer("english")


def english_tokens(text):
    acronyms = {s.casefold() for s in re.findall(r"\b[A-Z]{2,}\b", text)}
    # Also protect common legal initialisms when the query uses lower case.
    protected = acronyms | {"ai", "eu", "gpai", "sme", "smes", "gdpr"}
    return [
        _stem().stemWord(t) if t.isascii() and t.isalpha() and t not in protected else t
        for t in tokenize(text)
    ]


def lexical_data(chunks, tokenizer, render=contextual_text):
    lengths, postings, payloads = {}, defaultdict(dict), {}
    for chunk in chunks:
        cid = chunk["chunk_id"]
        tokens = tokenizer(render(chunk))
        payloads[cid], lengths[cid] = chunk, len(tokens)
        for term, count in Counter(tokens).items():
            postings[term][cid] = count
    return dict(payloads=payloads, lengths=lengths, postings=postings)


def query_bundle(dense, sparse, original, targets, depth, rrf_k=60):
    """Run each supplied query independently. Empty targets selects the original."""
    queries = []
    union = {}
    for query in targets or [original]:
        started = perf_counter()
        d = dense.search(query, depth, {})
        b = sparse.search(query, depth, {})
        fused = fuse(d, b, rrf_k)
        ids = [r.chunk["chunk_id"] for r in fused]
        union.update(dict.fromkeys(ids))
        queries.append(
            dict(
                query=query,
                dense=[c["chunk_id"] for c, _ in d],
                bm25=[c["chunk_id"] for c, _ in b],
                hybrid=ids,
                milliseconds=(perf_counter() - started) * 1000,
            )
        )
    return dict(original=original, queries=queries, union=list(union))


def fuse_lists(channels, weights, k=60):
    scores = Counter()
    for rows, weight in zip(channels, weights, strict=True):
        for rank, cid in enumerate(dict.fromkeys(rows), 1):
            scores[cid] += weight / (k + rank)
    return sorted(scores, key=lambda cid: (-scores[cid], cid))


def channel_reservation(channels, seats=2):
    reserved = [cid for row in zip_longest(*(s[:seats] for s in channels)) for cid in row if cid]
    return list(dict.fromkeys(reserved + fuse_lists(channels, [1] * len(channels))))


def reserve_targets(streams, k=10, seats=2):
    chosen = []
    for stream in streams:
        fresh = [cid for cid in dict.fromkeys(stream) if cid not in chosen]
        chosen.extend(fresh[: min(seats, k - len(chosen))])
    return list(dict.fromkeys(chosen + fuse_lists(streams, [1] * len(streams))))[:k]


def structure_text(chunk, variant):
    body = contextual_text(chunk)
    if variant == "original":
        return body
    if variant not in {"hierarchy", "parent"}:
        raise ValueError(variant)
    fields = ("chapter", "section", "article", "annex", "recital", "paragraph", "point", "subpoint")
    path = ["Regulation (EU) 2024/1689"] + [f"{k.title()} {chunk[k]}" for k in fields if chunk.get(k)]
    if variant == "parent":
        parent = next((r for r in reversed(chunk["context"]) if r["lead_text"]), None)
        if parent:
            path.append(parent["lead_text"][:360])
    return "\n".join([*path, body])


def neighbors(ranked, by_id, siblings, k):
    chosen, extra = [], {}
    for cid in ranked:
        if len(chosen) >= k:
            break
        if cid in chosen:
            continue
        chosen.append(cid)
        chunk = by_id[cid]
        group = siblings.get(chunk["parent_chunk_id"], []) if chunk["parent_chunk_id"] else []
        for peer in group:
            if len(chosen) >= k or len(extra) >= 2:
                break
            if abs(peer["chunk_index"] - chunk["chunk_index"]) == 1 and peer["chunk_id"] not in chosen:
                added = peer["chunk_id"]
                chosen.append(added)
                extra[added] = {
                    "from": cid,
                    "parent": chunk["parent_chunk_id"],
                    "locator": peer["source_xml_locator"],
                }
    return chosen, extra
