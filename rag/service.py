"""Coordinate retrieval, generation, cache invalidation and telemetry."""

from dataclasses import dataclass
from functools import lru_cache
from threading import RLock
from time import perf_counter

import numpy as np

from .answer import answer
from .cache import Cache
from .metrics import Metrics
from .search import Search


@dataclass
class Work:
    start: float
    key: str
    result: dict
    cached: bool


class Service:
    def __init__(self, library, reranker, provider=None, redis_url=None):
        self.library = library
        self.reranker = reranker
        self.provider = provider
        self.cache = Cache(redis_url)
        self.metrics = Metrics(library)
        self.lock = RLock()
        self.index = lru_cache(maxsize=6)(
            lambda scope: Search(library, scope, reranker)
        )

    def close(self):
        self.index.cache_clear()
        self.cache.close()
        if self.provider:
            self.provider.client.close()

    def changed(self):
        with self.lock:
            self.index.cache_clear()
            self.cache.invalidate()

    def prepare(self, q):
        start = perf_counter()
        with self.lock:
            key = self.cache.key("answer", q.model_dump())
            vector_key = self.cache.key("embedding", q.question)
            index = self.index(q.document_id)
        cached = self.cache.get(key)
        if cached is not None:
            return Work(start, key, cached, True)
        vector = self.cache.get(vector_key)
        vector_hit = vector is not None
        if vector is None:
            vector = self.library.encoder.embed([q.question])[0]
            self.cache.put(vector_key, vector.tolist())
        hits = index.retrieve(
            q.question,
            k=q.k,
            mode=q.mode,
            query_vector=np.asarray(vector, dtype=np.float32),
        )
        trace = {
            "mode": q.mode,
            "embedding_cached": vector_hit,
            "strategy": "extractive",
            "retrieval_ms": round((perf_counter() - start) * 1000, 2),
            "cost_usd": 0.0,
            "prompt": None,
            "fallback": False,
        }
        return Work(start, key, {"hits": hits, "trace": trace}, False)

    def finish(self, q, work):
        result = work.result
        trace = result["trace"]
        if work.cached:
            trace.update(
                cost_usd=0.0,
                retrieval_ms=0,
                embedding_cached=None,
                usage={"input": 0, "output": 0, "unit": "tokens this request"},
            )
        else:
            result.update(
                answer(
                    q.question,
                    result["hits"],
                    self.reranker if q.mode == "rerank" else None,
                )
            )
            tokenizer = self.library.encoder.splitter

            def length(text):
                return len(tokenizer.encode(text, add_special_tokens=False).ids)

            trace["usage"] = {
                "unit": "WordPieces",
                "input": length(q.question)
                + sum(length(h["text"]) for h in result["hits"]),
                "output": length(result["answer"]),
            }
            if not result["abstained"] and self.provider:
                self.provider.generate(q.question, result, trace)
            if not trace["fallback"]:
                self.cache.put(work.key, result)
        elapsed = round((perf_counter() - work.start) * 1000, 2)
        trace.update(cached=work.cached, latency_ms=elapsed)
        trace["id"] = self.metrics.record(
            q.mode,
            elapsed,
            work.cached,
            result["abstained"],
            trace["cost_usd"],
            trace["fallback"],
        )
        return result
