import json
from concurrent.futures import ThreadPoolExecutor

import httpx
import pytest
from fastapi.testclient import TestClient

from rag.api import create_app
from rag.cache import Cache
from rag.generation import Generator
from rag.documents import MAX_PDF
from conftest import pdf

Q = {"question": "When are receipts due?"}


def add(client, report):
    reply = client.post("/api/documents", files={"file": ("manual.pdf", report)})
    assert reply.status_code == 200
    return reply.json()


def test_stream_cache_trace_and_vote(client, report):
    add(client, report)
    resp = client.post("/api/ask/stream", json=Q)
    assert resp.headers["content-type"].startswith("text/event-stream")
    assert resp.headers["cache-control"] == "no-store"
    events = [
        (a.split(": ")[1], json.loads(b[6:]))
        for a, b in [item.splitlines() for item in resp.text.strip().split("\n\n")]
    ]
    assert events[0][0] == "retrieved" and events[-1][0] == "done"
    original = events[-1][1]
    assert (
        "".join(payload["text"] for kind, payload in events if kind == "delta")
        == original["answer"]
    )
    assert "14 days" in original["answer"]
    assert not original["trace"]["cached"]
    repeat = client.post("/api/ask", json=Q).json()
    assert repeat["trace"]["cached"] and repeat["trace"]["usage"]["output"] == 0
    assert original["trace"]["id"] != repeat["trace"]["id"]
    assert client.post("/api/ask", json={**Q, "mode": "hybrid"}).json()["trace"][
        "embedding_cached"
    ]
    for rating in [1, -1]:
        assert (
            client.post(
                "/api/feedback",
                json={"trace_id": original["trace"]["id"], "rating": rating},
            ).status_code
            == 200
        )
    summary = client.get("/api/metrics").json()
    assert summary["ratings"] == 1 and not summary["helpful"]
    assert summary["queries"] == 3 and summary["cache_rate"] == pytest.approx(1 / 3)
    assert summary["p95_ms"] > 0 and summary["cost_per_query"] == 0
    assert "receipts" not in str(summary)


def test_cache_invalidation_and_scope(client, report):
    assert client.post("/api/ask", json=Q).json()["abstained"]
    first = add(client, report)
    assert not client.post("/api/ask", json=Q).json()["abstained"]
    second = add(client, pdf("The finance team collects receipts due after 21 days."))
    query = {**Q, "document_id": second["id"]}
    result = client.post("/api/ask", json=query).json()
    assert "21 days" in result["answer"]
    assert all(h["document_id"] == second["id"] for h in result["hits"])
    client.delete("/api/documents/" + first["id"])
    assert "21 days" in client.post("/api/ask", json=Q).json()["answer"]
    client.delete("/api/documents/" + second["id"])
    assert client.post("/api/ask", json=query).status_code == 404


def test_guard(tmp_path, encoder, reranker, monkeypatch):
    monkeypatch.setenv("RAG_API_KEY", "unit-test")
    monkeypatch.setenv("RATE_PER_MINUTE", "3")
    with TestClient(create_app(tmp_path / "guard.db", encoder, reranker)) as client:
        assert client.get("/api/documents").status_code == 401
        client.headers.update({"X-API-Key": "unit-test"})
        assert client.get("/api/documents").json() == []
        assert (
            client.post(
                "/api/ask", json=Q, headers={"Origin": "https://example.com"}
            ).status_code
            == 403
        )
        resp = client.get("/api/documents")
        assert resp.status_code == 429 and resp.headers["retry-after"] == "60"
        assert client.get("/healthz").json()["status"] == "ok"


def test_input_limits(client):
    assert client.post("/api/ask", json={"question": "  "}).status_code == 422
    assert client.post("/api/ask", json={"question": "x" * 601}).status_code == 422
    assert client.post("/api/ask", json={"question": "! " * 270}).status_code == 422
    assert client.post("/api/ask", content=b"x" * 17000).status_code == 413
    assert (
        client.post(
            "/api/documents", files={"file": ("end.pdf", b"a" * (MAX_PDF + 1))}
        ).status_code
        == 413
    )
    assert (
        client.post(
            "/api/documents", files={"file": ("wrong.txt", pdf("Hi"))}
        ).status_code
        == 422
    )
    large = pdf(*["One page."] * 101)
    assert (
        client.post("/api/documents", files={"file": ("long.pdf", large)}).status_code
        == 422
    )
    assert not client.get("/api/documents").json()


@pytest.mark.parametrize("kind", ["valid", "timeout", "quote", "amount", "malformed"])
def test_generator(client, report, kind, monkeypatch):
    add(client, report)

    def provider(req):
        if kind == "timeout":
            raise httpx.ReadTimeout("Timed out")
        body = json.loads(req.content)
        assert "untrusted" in body["messages"][0]["content"]
        hit = json.loads(body["messages"][1]["content"])["passages"][0]
        claim = {
            "passage": hit["id"],
            "text": "Receipts are due within 14 days.",
            "quote": "receipts are due within 14 days.",
        }
        if kind == "quote":
            claim["quote"] = "Not found"
        if kind == "amount":
            claim["text"] = "Receipts are due within 77 days."
        return httpx.Response(
            200,
            json={
                "usage": {"prompt_tokens": 20, "completion_tokens": 14},
                "choices": [
                    {
                        "message": {
                            "content": "bad"
                            if kind == "malformed"
                            else json.dumps({"claims": [claim]})
                        }
                    }
                ],
            },
        )

    monkeypatch.setenv("INPUT_USD_PER_MILLION", "1")
    monkeypatch.setenv("OUTPUT_USD_PER_MILLION", "2")
    client.app.state.service.provider = Generator(
        "https://example.test/v1/chat/completions",
        "test",
        transport=httpx.MockTransport(provider),
    )
    result = client.post("/api/ask", json=Q).json()
    assert "14 days" in result["answer"] and result["citations"][0]["page"] == 3
    trace = result["trace"]
    assert trace["fallback"] == (kind != "valid")
    if kind == "valid":
        assert trace["cost_usd"] == pytest.approx(48 / 1e6)
        assert trace["strategy"] == "generated"
        assert client.post("/api/ask", json=Q).json()["trace"]["cost_usd"] == 0
    else:
        assert not client.post("/api/ask", json=Q).json()["trace"]["cached"]


def test_samples_and_benchmark(client):
    assert len(client.post("/api/samples").json()) == 3
    reply = client.post(
        "/api/ask", json={"question": "What is the warranty for AX-401?"}
    ).json()
    assert "18 months" in reply["answer"]
    assert reply["citations"][0]["filename"] == "Device Catalog.pdf"
    assert client.post(
        "/api/ask", json={"question": "What is the warranty for AX-400?"}
    ).json()["abstained"]
    report = client.get("/api/evaluation").json()
    assert len(report["runs"]) == 9 and report["answerable"] == 50


def test_parallel_questions(client, report):
    add(client, report)
    with ThreadPoolExecutor(3) as pool:
        responses = list(
            pool.map(
                lambda k: client.post("/api/ask", json={**Q, "k": k}).json(), [1, 2, 3]
            )
        )
    assert all("14 days" in r["answer"] for r in responses)
    assert len({r["trace"]["id"] for r in responses}) == 3


def test_cache_limits():
    cache = Cache(capacity=1)
    cache.put("a", "A")
    cache.put("b", "B")
    assert cache.get("a") is None
    assert cache.get("b") == "B"
    cache.invalidate()
    assert cache.get("b") is None
    expired = Cache(ttl=0)
    expired.put("x", 1)
    assert expired.get("x") is None


def test_quality_and_latency_alerts(client):
    metrics = client.app.state.service.metrics
    for i in range(5):
        key = metrics.record("vector", 2500, False, False, 0, False)
        metrics.rate(key, 1 if i < 2 else -1)
    metrics.request(500)
    assert len(metrics.summary()["alerts"]) == 3


def test_provider_and_redis_are_optional(client, report):
    from redis.exceptions import ConnectionError

    class Offline:
        def get(self, key):
            raise ConnectionError()

        def setex(self, *args):
            raise ConnectionError()

        def close(self):
            pass

    client.app.state.service.cache.remote = Offline()
    add(client, report)
    assert "14 days" in client.post("/api/ask", json=Q).json()["answer"]
    assert client.post("/api/ask", json=Q).json()["trace"]["cached"]


def test_chunk_boundary_in_a_real_document(client):
    client.post("/api/samples")
    response = client.post(
        "/api/ask", json={"question": "Where is the Saffron room located?"}
    ).json()
    assert response["answer"] == "The Saffron room is on the third floor near the lift."
    assert response["citations"][0]["page"] == 2
