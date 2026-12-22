import pymupdf
import pytest
from fastapi.testclient import TestClient

from rag.api import create_app
from rag.model import Encoder


@pytest.fixture(scope="session")
def encoder():
    return Encoder()


@pytest.fixture
def client(tmp_path, encoder):
    with TestClient(create_app(tmp_path / "test.db", encoder)) as client:
        yield client


def pdf(*pages):
    with pymupdf.open() as doc:
        for text in pages:
            page = doc.new_page()
            if text:
                assert page.insert_textbox((40, 40, 550, 790), text, fontsize=10) >= 0
        return doc.tobytes()


@pytest.fixture
def report():
    return pdf(
        "Coastal survey. The field office is in Mumbai.",
        "",
        "Under the travel policy, receipts are due within 14 days. Use the finance portal.",
    )
