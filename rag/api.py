"""AskPDF's single-workspace HTTP API and React host."""

import asyncio
import json
import logging
import os
import re
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, ConfigDict, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware

from evaluation.handbooks import BOOKS, make_pdf
from .documents import DEFAULT_SIZE, MAX_PDF
from .generation import Generator
from .guard import Guard
from .model import CrossEncoder, Encoder
from .search import Mode
from .service import Service
from .store import Library

ROOT = Path(__file__).resolve().parents[1]
logger = logging.getLogger("folio.api")


class Question(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    question: str = Field(min_length=1, max_length=600)
    document_id: str | None = Field(None, pattern="^[a-f0-9]{64}$")
    mode: Mode = "rerank"
    k: int = Field(5, ge=1, le=10)


class Feedback(BaseModel):
    trace_id: str = Field(pattern="^[a-f0-9]{32}$")
    rating: Literal[-1, 1]


def event(name, payload):
    return f"event: {name}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


def create_app(path=None, encoder=None, reranker=None):
    @asynccontextmanager
    async def lifespan(app):
        library = Library(
            path or os.getenv("RAG_DB", "data/library.db"), encoder or Encoder()
        )
        svc = Service(
            library,
            reranker or CrossEncoder(),
            Generator.configured(),
            os.getenv("REDIS_URL"),
        )
        app.state.service = svc
        app.state.pool = ThreadPoolExecutor(max_workers=3)
        app.state.slots = asyncio.Semaphore(6)
        app.state.writing = asyncio.Lock()
        try:
            yield
        finally:
            app.state.pool.shutdown(cancel_futures=True)
            svc.close()

    key = os.getenv("RAG_API_KEY", "")
    # Guard authenticates before body parsing. This dependency also exposes the
    # header to the OpenAPI client when workspace protection is enabled.
    auth = [Depends(APIKeyHeader(name="X-API-Key", auto_error=False))] if key else []
    app = FastAPI(
        title="AskPDF · Production RAG API",
        version="3.0.0",
        lifespan=lifespan,
        dependencies=auth,
    )
    app.add_middleware(
        Guard,
        key=key,
        limit=int(os.getenv("RATE_PER_MINUTE", "90")),
    )
    hosts = os.getenv("ALLOWED_HOSTS", "127.0.0.1,localhost,testserver").split(",")
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[h.strip() for h in hosts])

    def service():
        return app.state.service

    @app.middleware("http")
    async def telemetry(request: Request, call_next):
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            if request.url.path.startswith("/api/"):
                await asyncio.to_thread(service().metrics.request, status)

    async def run(fn, *args, timeout=25):
        """A timed-out inference keeps its slot until its worker really finishes."""
        slots = app.state.slots
        if slots.locked():
            raise HTTPException(503, "All workers are busy. Try again shortly.")
        await slots.acquire()
        job = asyncio.get_running_loop().run_in_executor(app.state.pool, fn, *args)
        job.add_done_callback(lambda _job: slots.release())
        try:
            return await asyncio.wait_for(asyncio.shield(job), timeout)
        except TimeoutError as e:
            raise HTTPException(504, "The operation timed out.") from e

    @app.get("/healthz")
    def health():
        with service().library.connection() as db:
            db.execute("SELECT id FROM documents LIMIT 1").fetchone()
        return {"status": "ok"}

    @app.get("/api/documents")
    def documents():
        return service().library.documents()

    def index(sources):
        svc = service()
        try:
            return [svc.library.add(name, raw) for name, raw in sources]
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
        finally:
            svc.changed()

    @app.post("/api/documents")
    async def upload(file: UploadFile):
        filename = Path((file.filename or "").replace("\\", "/")).name
        if (
            not filename.lower().endswith(".pdf")
            or len(filename) > 180
            or not filename.isprintable()
        ):
            raise HTTPException(422, "Choose a PDF with a valid filename.")
        raw = await file.read(MAX_PDF + 1)
        if len(raw) > MAX_PDF:
            raise HTTPException(413, "PDFs must be 10 MiB or smaller.")
        if app.state.writing.locked():
            raise HTTPException(409, "Another document change is in progress.")
        async with app.state.writing:
            return (await run(index, [(filename, raw)], timeout=90))[0]

    @app.post("/api/samples")
    async def samples():
        """Add the fictional handbooks through the same PDF indexing pipeline."""
        if app.state.writing.locked():
            raise HTTPException(409, "Another document change is in progress.")
        async with app.state.writing:
            return await run(
                index, [(name, make_pdf(name)) for name in BOOKS], timeout=90
            )

    @app.delete("/api/documents/{document_id}", status_code=204)
    async def delete(document_id: str):
        if app.state.writing.locked():
            raise HTTPException(409, "Another document change is in progress.")
        async with app.state.writing:
            if not await run(service().library.remove, document_id):
                raise HTTPException(404, "Document not found.")
            service().changed()

    async def prepare(q):
        if q.document_id and not any(
            d["id"] == q.document_id for d in service().library.documents()
        ):
            raise HTTPException(404, "Document not found.")
        if len(service().library.encoder.splitter.encode(q.question).ids) > 256:
            raise HTTPException(422, "Use a shorter question (254 tokens maximum).")
        return await run(service().prepare, q)

    @app.post("/api/ask")
    async def ask(q: Question):
        return await run(service().finish, q, await prepare(q))

    @app.post("/api/ask/stream")
    async def stream(q: Question):
        work = await prepare(q)

        async def generate():
            yield event(
                "retrieved", {"count": len(work.result["hits"]), "cached": work.cached}
            )
            try:
                result = await run(service().finish, q, work)
            except Exception:
                logger.exception("Processing the answer failed.")
                yield event(
                    "failed", {"detail": "Answer processing failed. Retry the query."}
                )
                return
            # Do not expose unverified provider tokens. Stream only validated answer text.
            for part in re.findall(r".{1,48}(?:\s+|$)|.{1,48}", result["answer"], re.S):
                yield event("delta", {"text": part})
            yield event("done", result)

        return StreamingResponse(
            generate(),
            media_type="text/event-stream",
            headers={"X-Accel-Buffering": "no"},
        )

    @app.post("/api/feedback")
    def rate(feedback: Feedback):
        if not service().metrics.rate(feedback.trace_id, feedback.rating):
            raise HTTPException(404, "Answer not found.")
        return {"rating": feedback.rating}

    @app.get("/api/metrics")
    def metrics():
        return {
            **service().metrics.summary(),
            "generator": service().provider.model if service().provider else None,
        }

    @app.get("/api/evaluation")
    def evaluation():
        report = ROOT / "evaluation" / "results.json"
        if not report.is_file():
            raise HTTPException(404, "Generate evaluation results first.")
        return JSONResponse(
            {**json.loads(report.read_text()), "default_size": DEFAULT_SIZE}
        )

    frontend = ROOT / "web" / "dist"
    if frontend.is_dir():
        app.mount("/", StaticFiles(directory=frontend, html=True), name="web")
    return app


app = create_app()
