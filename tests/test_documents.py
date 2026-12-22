import numpy as np
import pytest

from rag.documents import chunks
from rag.store import Library
from conftest import pdf


def test_upload_cite_refuse_and_delete(client, report):
    def upload():
        response = client.post(
            "/api/documents", files={"file": ("../guide.pdf", report)}
        )
        assert response.status_code == 200
        return response.json()

    doc = upload()
    assert doc["pages"] == 3 and doc["chunks"] == 2
    assert upload() == doc
    assert client.get("/api/documents").json() == [doc]
    q = {"question": "When are receipts due?"}
    response = client.post("/api/ask", json=q).json()
    cite = response["citations"][0]
    assert cite["filename"] == "guide.pdf" and cite["page"] == 3
    assert "14 days" in response["answer"] == cite["quote"]
    assert cite["quote"] in response["hits"][0]["text"]
    refusal = client.post("/api/ask", json={"question": "How far is the moon?"}).json()
    assert refusal["abstained"] and not refusal["citations"]
    assert client.delete(f"/api/documents/{doc['id']}").status_code == 204
    assert not client.post("/api/ask", json=q).json()["hits"]


def test_chunk_offsets(encoder):
    page = " ".join(["red", "green", "blue", "yellow"] * 100)
    parts = list(chunks(["", page], encoder.splitter, size=100, overlap=20))
    assert len(parts) == 5
    assert all(p == 2 and text in page for p, text in parts)
    assert parts[0][1].split()[-20:] == parts[1][1].split()[:20]


def test_persistent_scoped_index(tmp_path, encoder, report):
    path = tmp_path / "index.db"
    first = Library(path, encoder)
    doc = first.add("guide.pdf", report)
    first.add("other.pdf", pdf("The mountain tour begins in Delhi."))
    reopened = Library(path, encoder)
    passages, matrix = reopened.snapshot(doc["id"])
    assert len(passages) == 2 and matrix.shape == (2, 384)
    np.testing.assert_allclose(np.linalg.norm(matrix, axis=1), 1, atol=1e-5)


@pytest.mark.parametrize("data", [b"bad", b"%PDF-not-a-pdf", pdf("")])
def test_bad_file(client, data):
    assert (
        client.post("/api/documents", files={"file": ("bad.pdf", data)}).status_code
        == 422
    )
    assert client.get("/api/documents").json() == []
