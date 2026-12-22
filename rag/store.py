"""Durable, exact vector search for a small document collection."""

import hashlib
import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from .documents import DEFAULT_SIZE, chunks, read_pages
from .model import Encoder


@dataclass(frozen=True)
class Passage:
    id: int
    document_id: str
    filename: str
    page: int
    text: str


class Library:
    def __init__(self, path, encoder: Encoder):
        self.path = Path(path)
        self.path.parent.mkdir(exist_ok=True, parents=True)
        self.encoder = encoder
        with self.connection() as db:
            db.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY, filename TEXT NOT NULL, pages INTEGER NOT NULL,
                    chunks INTEGER NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS passages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    document_id TEXT REFERENCES documents(id) ON DELETE CASCADE,
                    page INTEGER NOT NULL, text TEXT NOT NULL, vector BLOB NOT NULL
                );
                CREATE INDEX IF NOT EXISTS by_document ON passages(document_id);
            """)

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        try:
            with db:
                yield db
        finally:
            db.close()

    def documents(self):
        with self.connection() as db:
            return [
                dict(r)
                for r in db.execute("SELECT * FROM documents ORDER BY rowid DESC")
            ]

    def add(self, filename: str, raw: bytes, size=DEFAULT_SIZE):
        key = hashlib.sha256(raw).hexdigest()
        existing = next((doc for doc in self.documents() if doc["id"] == key), None)
        if existing:
            return existing
        pages = read_pages(raw)
        parts = list(chunks(pages, self.encoder.splitter, size))
        if not parts:
            raise ValueError("The document contains no indexable text.")
        if len(parts) > 1500:
            raise ValueError(
                "The document exceeds 1500 chunks. Split it into smaller files."
            )
        vectors = self.encoder.embed([text for _, text in parts])
        with self.connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if (
                db.execute("SELECT count(*) FROM passages").fetchone()[0] + len(parts)
                > 10000
            ):
                raise ValueError(
                    "The library is full. Remove a document to free space."
                )
            inserted = db.execute(
                "INSERT OR IGNORE INTO documents(id,filename,pages,chunks) VALUES (?,?,?,?)",
                (key, filename, len(pages), len(parts)),
            )
            if inserted.rowcount:
                db.executemany(
                    "INSERT INTO passages(document_id,page,text,vector) VALUES(?,?,?,?)",
                    [
                        (key, page, text, vector.astype("<f4").tobytes())
                        for (page, text), vector in zip(parts, vectors, strict=True)
                    ],
                )
            return dict(
                db.execute("SELECT * FROM documents WHERE id=?", (key,)).fetchone()
            )

    def remove(self, key):
        with self.connection() as db:
            return db.execute("DELETE FROM documents WHERE id=?", (key,)).rowcount

    def snapshot(self, document_id=None):
        sql = """SELECT p.id, document_id, filename, page, text, vector FROM passages p
                 JOIN documents d ON d.id = p.document_id"""
        params = ()
        if document_id:
            sql += " WHERE document_id=?"
            params = (document_id,)
        with self.connection() as db:
            rows = db.execute(sql + " ORDER BY p.id", params).fetchall()
        passages = [Passage(*row[:5]) for row in rows]
        vectors = np.array([np.frombuffer(row["vector"], dtype="<f4") for row in rows])
        return passages, vectors
