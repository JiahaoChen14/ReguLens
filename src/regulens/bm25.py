"""Persistent English legal BM25 index with independent filtering."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
from math import log1p
import re
import unicodedata

from .legal_structure import annex_key
from .retrieval_data import IndexStateError, contextual_text, write_json

TOKENIZATION = {
    "version": 1, "normalization": "NFKC and casefold",
    "words": "Unicode alphanumeric and hyphen compounds",
    "legal_references": "article, paragraph, annex, EU regulation number",
    "phrases": ["high risk ai system", "conformity assessment"],
}
K1 = 1.2
B = 0.75
WORD = re.compile(r"[^\W_]+(?:-[^\W_]+)*")
ARTICLE = re.compile(r"\b(?:article|art\.?)\s*(\d+[a-z]?)(?:\s*\(\s*(\d+[a-z]?)\s*\))?")
ANNEX = re.compile(r"\bannex\s+([ivxlcdm]+|\d+)\b")
EU_NUMBER = re.compile(r"\b(?:regulation\s*)?(?:\(?eu\)?\s*)?(\d{4})\s*[/‐‑‒–—-]\s*(\d{2,5})\b")
HIGH_RISK = re.compile(r"\bhigh[\s-]+risk[\s-]+ai[\s-]+systems?\b")
CONFORMITY = re.compile(r"\bconformity[\s-]+assessments?\b")
DASHES = str.maketrans("‐‑‒–—", "-----")


def tokenize(text):
    text = unicodedata.normalize("NFKC", text).casefold().translate(DASHES)
    words = WORD.findall(text)
    tokens = words + [part for word in words if "-" in word for part in word.split("-")]
    for article, paragraph in ARTICLE.findall(text):
        tokens.append(f"article:{article}")
        if paragraph:
            tokens.append(f"article:{article}:{paragraph}")
    tokens.extend(f"annex:{annex_key(value).lower()}" for value in ANNEX.findall(text))
    tokens.extend(f"eu:{year}/{number}" for year, number in EU_NUMBER.findall(text))
    tokens.extend("high_risk_ai_system" for _ in HIGH_RISK.finditer(text))
    tokens.extend("conformity_assessment" for _ in CONFORMITY.finditer(text))
    return tokens


def index_identity(corpus):
    return {**corpus.identity, "tokenization": TOKENIZATION, "k1": K1, "b": B}


def index_path(config, corpus):
    identity = json.dumps(index_identity(corpus), sort_keys=True).encode()
    return config.manifest.parent / f"bm25-{hashlib.sha256(identity).hexdigest()}.json"


class BM25Index:
    def __init__(self, data, tokenizer=tokenize):
        self.tokenizer = tokenizer
        self.payloads = data["payloads"]
        self.lengths = data["lengths"]
        self.postings = data["postings"]
        if not self.payloads or self.payloads.keys() != self.lengths.keys():
            raise IndexStateError("BM25 payloads and document lengths disagree")
        self.avg_length = sum(self.lengths.values()) / len(self.lengths)
        if self.avg_length <= 0:
            raise IndexStateError("BM25 index has no terms")

    @classmethod
    def load(cls, config, corpus):
        try:
            data = json.loads(index_path(config, corpus).read_text(encoding="utf-8"))
            if data["identity"] != index_identity(corpus):
                raise IndexStateError("BM25 index was built with different corpus or tokenization settings")
            return cls(data)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            raise IndexStateError("BM25 index is missing or unreadable. Run the Stage 03 index build") from exc

    def search(self, query, limit, filters):
        scores = defaultdict(float)
        document_count = len(self.payloads)
        for term in dict.fromkeys(self.tokenizer(query)):
            matches = self.postings.get(term, {})
            idf = log1p((document_count - len(matches) + 0.5) / (len(matches) + 0.5))
            for chunk_id, frequency in matches.items():
                if any(self.payloads[chunk_id].get(key) != value for key, value in filters.items()):
                    continue
                length_factor = 1 - B + B * self.lengths[chunk_id] / self.avg_length
                scores[chunk_id] += idf * frequency * (K1 + 1) / (frequency + K1 * length_factor)
        ranking = sorted(scores, key=lambda chunk_id: (-scores[chunk_id], chunk_id))
        return [(self.payloads[chunk_id], scores[chunk_id]) for chunk_id in ranking[:limit]]


def build_bm25(config, corpus, chunks):
    path = index_path(config, corpus)
    by_id = {chunk["chunk_id"]: chunk for chunk in chunks}
    try:
        index = BM25Index.load(config, corpus)
        if index.payloads == by_id:
            return path, True
    except IndexStateError:
        pass

    postings = defaultdict(dict)
    lengths = {}
    for chunk_id, chunk in by_id.items():
        terms = tokenize(contextual_text(chunk))
        lengths[chunk_id] = len(terms)
        for term, count in Counter(terms).items():
            postings[term][chunk_id] = count
    write_json(path, {
        "identity": index_identity(corpus), "built_at_utc": datetime.now(timezone.utc).isoformat(),
        "payloads": by_id, "lengths": lengths, "postings": postings,
    })
    return path, False
