import pytest

from rag.search import BM25, Search, fuse
from rag.store import Library, Passage
from conftest import pdf


def test_bm25_and_fusion():
    index = BM25(
        [
            Passage(1, "a", "a.pdf", 1, "Device TT-510 tracking."),
            Passage(2, "b", "b.pdf", 1, "Device TT-511 tracking."),
        ]
    )
    scores = index.score("Track TT-511")
    assert scores[1] > scores[0] == 0
    assert list(fuse([1, 2, 3], [3, 2], weight=2)) == [3, 2, 1]
    assert fuse([1, 2], []) == {1: 1 / 61, 2: 1 / 62}


def test_retrieval_modes(client, report):
    client.post("/api/documents", files={"file": ("guide.pdf", report)})
    for mode in ["vector", "hybrid", "rerank"]:
        response = client.post(
            "/api/ask",
            json={"question": "When are receipts due?", "mode": mode, "k": 1},
        ).json()
        assert response["citations"][0]["page"] == 3
        (hit,) = response["hits"]
        assert ("rrf" in hit) == (mode != "vector")
        assert ("rerank" in hit) == (mode == "rerank")
    assert (
        client.post("/api/ask", json={"question": "Where?", "mode": "bad"}).status_code
        == 422
    )


def test_exact_ids_and_shortlist(encoder, tmp_path):
    class Reverse:
        def score(self, question, texts):
            assert len(texts) == 20
            return list(range(20))

    library = Library(tmp_path / "index.db", encoder)
    library.add(
        "inventory.pdf",
        pdf(*(f"The warranty for unit RX-{i} is two years." for i in range(101, 131))),
    )
    index = Search(library, reranker=Reverse())
    hits = index.retrieve("Warranty for RX-112?", mode="rerank")
    assert len(hits) == 5 and hits[0]["page"] == 12
    with pytest.raises(ValueError):
        Search(library).retrieve("RX-112", mode="rerank")


def test_real_cross_encoder(reranker):
    good, bad = reranker.score(
        "Where is the train station?",
        ["The railway terminal is on Lake Street.", "Flowers grow in Kolkata."],
    )
    assert good > bad


def test_quote_repaired_only_inside_its_page():
    from rag.answer import full_sentence

    quote = "The room is near the"
    start = {"document_id": "d", "id": 1, "page": 1, "text": "Meet here. " + quote}
    wrong = {**start, "id": 2, "page": 2, "text": quote + " hall."}
    complete = {**start, "id": 3, "text": quote + " lift. End."}
    assert full_sentence(start, quote, [start, wrong]) == (start, quote)
    assert full_sentence(start, quote, [start, wrong, complete]) == (
        complete,
        quote + " lift.",
    )
