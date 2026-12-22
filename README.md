# Folio · Hybrid search and reranking

**v2** builds on the v1 document library. Folio is a local FastAPI application for asking questions about searchable PDFs. It splits each page into 192 WordPiece tokens with a 32-token overlap, embeds the passages with quantized MiniLM and stores the normalized vectors and source text in SQLite. The API returns five ranked passages by default. The answer is a sentence from a matching passage, with a filename, one-based PDF page and supporting quote. Weak evidence produces an explicit “I don't know” response. This version uses extractive answers.

## Run locally

Use Python 3.12 and a private machine. The first startup downloads the pinned ONNX weights and tokenizers from Hugging Face. No API key is needed.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m uvicorn rag.api:app
```

Open [the interactive API](http://127.0.0.1:8000/docs) or use curl.

```sh
curl -F file=@guide.pdf http://127.0.0.1:8000/api/documents
curl -H 'Content-Type: application/json' -d '{"question":"When are receipts due?"}' http://127.0.0.1:8000/api/ask
```

Use the returned document ID as `document_id` to restrict a query. List or delete sources through `/api/documents`. The index at `data/library.db` contains extracted text. There is no OCR or access control in this version. Keep it on localhost.

## Compare search modes

Pass a `mode` with the same question and document scope on each request.

| Mode | How passages are ranked | Inspect in each hit |
| --- | --- | --- |
| `vector` | Exact cosine on normalized MiniLM embeddings | `cosine` |
| `hybrid` | BM25 and vector ranks combined with reciprocal rank fusion | `bm25`, `rrf` |
| `rerank` (default) | Score the top 20 fused candidates with the MS MARCO MiniLM cross-encoder, prioritizing exact identifiers | `rerank` logit |

The two indexes share passage IDs. Each retriever nominates up to 50 candidates. Fusion sums 1 / (60 + rank) per list, ignoring absent matches. The reranker jointly encodes each question and passage. Scores from different stages have different scales.
