import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from pydantic import BaseModel, Field

from .answer import answer
from .model import CrossEncoder, Encoder
from .search import Mode, Search
from .store import Library


class Question(BaseModel):
    question: str = Field(min_length=1, max_length=600)
    document_id: str | None = None
    mode: Mode = "rerank"
    k: int = Field(5, ge=1, le=10)


def create_app(path=None, encoder=None, reranker=None):
    @asynccontextmanager
    async def lifespan(app):
        app.state.library = Library(
            path or os.getenv("RAG_DB", "data/library.db"), encoder or Encoder()
        )
        app.state.reranker = reranker or CrossEncoder()
        yield

    app = FastAPI(title="Folio · Document Q&A", version="2.0", lifespan=lifespan)

    @app.get("/api/documents")
    def documents():
        return app.state.library.documents()

    @app.post("/api/documents")
    def upload(file: UploadFile):
        filename = Path((file.filename or "document.pdf").replace("\\", "/")).name
        try:
            return app.state.library.add(filename, file.file.read())
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.delete("/api/documents/{document_id}", status_code=204)
    def delete(document_id: str):
        if not app.state.library.remove(document_id):
            raise HTTPException(404, "Document not found.")

    @app.post("/api/ask")
    def ask(q: Question):
        search = Search(app.state.library, q.document_id, app.state.reranker)
        return answer(q.question, search.retrieve(q.question, q.k, q.mode))

    return app


app = create_app()
