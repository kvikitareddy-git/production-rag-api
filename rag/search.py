"""Search the same passage IDs with dense vectors, BM25 or a two-stage ranker."""

from collections import Counter, defaultdict
from dataclasses import asdict
from math import log1p
from typing import Literal

import numpy as np

from .answer import STOP, terms

Mode = Literal["vector", "hybrid", "rerank"]


class BM25:
    """An in-memory inverted index. Robertson IDF with positive smoothing."""

    def __init__(self, passages, k1=1.5, b=0.75):
        self.postings = defaultdict(list)
        lengths = []
        for i, passage in enumerate(passages):
            words = [word for word in terms(passage.text) if word not in STOP]
            lengths.append(len(words))
            for word, count in Counter(words).items():
                self.postings[word].append((i, count))
        self.n = len(lengths)
        mean = max(1.0, sum(lengths) / max(1, self.n))
        self.norm = [k1 * (1 - b + b * length / mean) for length in lengths]
        self.k1 = k1

    def score(self, question):
        scores = np.zeros(self.n)
        for word in set(terms(question)):
            postings = self.postings.get(word, ())
            df = len(postings)
            idf = log1p((self.n - df + 0.5) / (df + 0.5))
            for i, count in postings:
                scores[i] += idf * count * (self.k1 + 1) / (count + self.norm[i])
        return scores


def fuse(vector_order, lexical_order, weight=1.0, offset=60):
    """Weighted reciprocal rank fusion. Unmatched terms give no lexical votes."""
    total = defaultdict(float)
    for ranking, factor in ((vector_order, 1.0), (lexical_order, weight)):
        for rank, i in enumerate(ranking, 1):
            total[int(i)] += factor / (offset + rank)
    return dict(sorted(total.items(), key=lambda pair: -pair[1]))


class Search:
    def __init__(self, library, document_id=None, reranker=None):
        self.encoder = library.encoder
        self.passages, self.vectors = library.snapshot(document_id)
        self.bm25 = BM25(self.passages)
        self.reranker = reranker

    def retrieve(
        self, question, k=5, mode: Mode = "vector", weight=1.0, query_vector=None
    ):
        if not self.passages:
            return []
        if query_vector is None:
            query_vector = self.encoder.embed([question])[0]
        similarities = self.vectors @ query_vector
        order = np.argsort(-similarities, kind="stable")[:50]
        hits = {}
        if mode != "vector":
            lexical = self.bm25.score(question)
            matches = [
                i for i in np.argsort(-lexical, kind="stable")[:50] if lexical[i] > 0
            ]
            scores = fuse(order, matches, weight)
            order = list(scores)[:20]
            hits = {
                i: {"bm25": round(float(lexical[i]), 5), "rrf": round(scores[i], 7)}
                for i in order
            }

        if mode == "rerank":
            if self.reranker is None:
                raise ValueError("A cross-encoder is required.")
            logits = self.reranker.score(
                question, [self.passages[i].text for i in order]
            )
            for i, score in zip(order, logits, strict=True):
                hits[i]["rerank"] = round(score, 5)
            # Preserve exact identifiers even when the neural model confuses similar SKUs.
            identifiers = {t for t in terms(question) if any(c.isdigit() for c in t)}

            def priority(i):
                words = set(terms(self.passages[i].text))
                return (identifiers <= words, hits[i]["rerank"])

            order = sorted(order, key=priority, reverse=True)
        return [
            {
                **asdict(self.passages[i]),
                "cosine": round(float(similarities[i]), 5),
                **hits.get(i, {}),
            }
            for i in order[:k]
        ]
