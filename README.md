# AskPDF · Document Q&A with citations

**Ask a PDF a question, then open the page that supports the answer.**

[Try the live demo](https://kvikitareddy-git.github.io/production-rag-api/) · [Compare search methods](#what-the-benchmark-showed) · [Run the API](#quick-start) · [How the browser demo works](#browser-demo)

> **What is the warranty for AX-401?**
>
> **18 months** · Device Catalog.pdf, page 1

Choose this question in the sample library and click the citation to check the highlighted passage. Change the model number to **MX-999** to see how AskPDF handles a question without supporting evidence. You can also open your own searchable PDF. The public demo processes files in your browser and clears them on refresh.

## What changed when I added reranking?

On 25 pages from three fictional documents, vector search returned the correct answer and page for **45 of 50** questions. Hybrid search with reranking and sentence scoring reached **50 of 50**. On a warmed CPU, 95% of queries finished within **119 ms** with reranking, compared with **1.79 ms** for vector search. The test excluded HTTP requests and caching.

**FastAPI · React · SQLite · ONNX Runtime · BM25 · Redis · Docker**

The default setup runs locally on a CPU. It uses a neural retriever and a cross-encoder to select a verbatim answer. No paid API key is required. For generated prose, you can enable a Chat Completions endpoint with citation checks and a local fallback.

## Quick start

With Docker Desktop running, open a terminal in the project folder and run

```sh
docker compose up --build --wait
```

Open [AskPDF](http://127.0.0.1:8000) and click one of the three sample questions. The first click indexes three fictional PDFs. You can also drop in a PDF with selectable text. The first build downloads the pinned models, then the container loads them offline.

1. Ask **What is the warranty for AX-401?** Open the citation and verify the **18 months** answer on page 1 of the device catalog.
2. Change the code to **MX-999**. The app should say it lacks evidence.
3. Repeat the first question to see a cache hit. Open **Analytics** to see latency, estimated model fees and feedback.
4. Open **Evaluation** to compare the three retrieval modes on the same questions. This view uses a saved benchmark, separate from live queries.

Run `docker compose down` to stop the app. The named volume retains the SQLite index.

## Three stages in one repository

| Stage | What changed | How to inspect it |
| --- | --- | --- |
| [v1](https://github.com/kvikitareddy-git/production-rag-api/tree/cf2554895cb1a4f272a19a8d754498a37e91df37) | Page-preserving PDF ingestion, overlapping chunks, MiniLM embeddings, vector search and cited answers | Run the v1 commit and open `/docs` |
| [v2](https://github.com/kvikitareddy-git/production-rag-api/tree/bf046b3e5b8a34ab6837e153e1a98b1ccec298c6) | BM25, reciprocal rank fusion, exact identifier preference and a neural reranker | Send the same query with `vector`, `hybrid` and `rerank` |
| [v3](https://github.com/kvikitareddy-git/production-rag-api/tree/0b7eb285a62c06fb38b8ac79746b467e3e1d133d) | Sentence scoring, evaluation, server-sent events, caching, request limits, feedback, dashboards, Docker and CI | Run the full React workspace |

Use `git log --oneline --reverse` to see the milestones. The links above open the exact code at each step.

## What the benchmark showed

The [evaluation set](evaluation/questions.csv) contains 50 questions with expected answer fragments, filenames and page numbers, plus eight unsupported questions. It covers 25 pages across three fictional documents. This is a development benchmark used to improve the system. Scores do not predict accuracy on new PDFs.

| Mode at 64 tokens | Recall@5 | MRR@5 | Correct answer and page | Correct refusals | Retrieval p95 | Full local pipeline p95 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Vector | 100% | 0.940 | 45/50 | 8/8 | 1.67 ms | 1.79 ms |
| Hybrid | 100% | 0.977 | 45/50 | 8/8 | 1.66 ms | 1.78 ms |
| Hybrid + rerank | 100% | 1.000 | 50/50 | 8/8 | 93.20 ms | 119.04 ms |

All modes found the right passage in the top five. Hybrid search improved its position, including for the similar codes LX-202 and LX-220. It also pushed a taxi question down to rank three. Reranking put the expected passage first on all 50 questions. The default mode also scores candidate sentences, so the answer improvement reflects both changes. The higher latency is visible in the table.

The reranked mode tied on answer accuracy at 64, 112 and 192 tokens. The 64-token setting had the lowest measured pipeline p95 at 119 ms, compared with 209 and 241 ms. It produced 75 chunks instead of 39 and 25, trading index space for shorter model inputs. Longer documents may need different settings.

See [all nine runs and individual misses](evaluation/results.json) and [how the scores are calculated](docs/evaluation.md). Latencies are from one warmed CPU run without the HTTP server, answer cache or optional generator.

## Run without Docker

Use Python 3.12 and Node.js 22.12+ on macOS or Linux. From the project root, run

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -c constraints.txt -r requirements-dev.txt
python -m rag.model
npm --prefix web ci --ignore-scripts
npm --prefix web run build
python -m uvicorn rag.api:app --host 127.0.0.1 --port 8000
```

On Windows, create the environment with `py -3.12 -m venv .venv` and activate it with `.venv\Scripts\Activate.ps1` in PowerShell. For frontend development, keep FastAPI running and run `npm --prefix web run dev` in another terminal. The Vite proxy sends API calls to port 8000.

## Browser demo

The demo runs the same React workspace with PDF.js, a WordPiece tokenizer and both pinned MiniLM models in a Web Worker through ONNX Runtime Web. The first question can download about 60 MB. A text search fallback is labeled in the answer when models are unavailable. Uploaded files, search history and votes stay in memory in the current tab. Refresh to clear them. The Evaluation page shows the Python benchmark, while Analytics shows this browser session.

The browser build accepts searchable PDFs up to 10 MiB, 100 pages and 800 passages. PDF.js text ordering can differ from PyMuPDF. Use the Docker version for persistent storage, shared Redis caching, API endpoints and the optional generator.

After installing the Python development requirements, build a local copy from the repository root.

```sh
python -m scripts.browser_assets
npm --prefix web ci --ignore-scripts
npm --prefix web/demo install --ignore-scripts
npm --prefix web run build:demo
python -m http.server 8100 --bind 127.0.0.1 --directory web/dist
```

Open [the local demo](http://127.0.0.1:8100). Run `npm --prefix web run build` to restore the API client before serving from FastAPI.

## API examples

[Interactive API documentation](http://127.0.0.1:8000/docs) is available while the app is running. If workspace protection is enabled, include the `X-API-Key` header on `/api/` requests.

```sh
curl -fsS -X POST http://127.0.0.1:8000/api/samples

curl -fsS -H 'Content-Type: application/json' \
  -d '{"question":"When are travel receipts due?","mode":"rerank","k":5}' \
  http://127.0.0.1:8000/api/ask

curl -N -H 'Content-Type: application/json' \
  -d '{"question":"Who manages the studio calendar?"}' \
  http://127.0.0.1:8000/api/ask/stream
```

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/api/documents` | Upload a PDF as multipart field `file` |
| GET | `/api/documents` | List filenames, IDs, page counts and chunk counts |
| DELETE | `/api/documents/{id}` | Delete indexed text and vectors and invalidate active cache entries |
| POST | `/api/samples` | Index the three sample handbooks |
| POST | `/api/ask` | Get an answer, citations, ranked passages and a trace |
| POST | `/api/ask/stream` | Receive `retrieved`, `delta` and `done` events, or `failed` after streaming begins |
| POST | `/api/feedback` | Submit `trace_id` and `rating` of 1 or -1 |
| GET | `/api/metrics` | Query statistics, HTTP counters and threshold alerts |
| GET | `/api/evaluation` | Read the checked-in benchmark |
| GET | `/healthz` | Check that startup completed and SQLite is readable |

Use `document_id` to restrict a query to one document. Without it, all indexed documents are searched. Set `k` from 1 to 10. Each question is independent. The streaming API announces retrieval first, then emits answer text in chunks after evidence checks. It never forwards unchecked provider tokens.

## How it works

1. **Read and split.** A separate PyMuPDF process extracts searchable text. Each chunk keeps a one-based PDF page number and source name. Overlap is 32 WordPiece tokens. A content digest prevents duplicate indexing.
2. **Index.** Quantized [MiniLM](https://huggingface.co/Xenova/all-MiniLM-L6-v2) produces 384-dimensional normalized vectors. SQLite stores text and vectors. A bounded set of in-memory search indexes supports exact cosine search and BM25 postings over the same passage IDs.
3. **Find evidence.** Each retriever nominates up to 50 passages. Reciprocal rank fusion combines their rankings. The [MS MARCO cross-encoder](https://huggingface.co/Xenova/ms-marco-MiniLM-L-6-v2) scores up to 20 fused passages. Exact numeric identifiers get priority.
4. **Answer.** The default mode scores candidate sentences from up to three leading hits. It checks numeric terms and minimum scores, looks for complete quotes in overlapping chunks on the same page and abstains on weak evidence. The two faster comparison modes use simpler lexical and cosine checks.
5. **Observe.** Inspect rank scores, latency, cache status, token counts and any generation prompt in Answer details. Live telemetry stores numerical metrics and feedback without question or answer text. See [operation and privacy notes](docs/operations.md).

## Tests and evaluation

```sh
python -m pytest -q
npm --prefix web test
python -m evaluation.run --check --output current-results.json
```

To run the desktop and mobile checks after building the frontend, install the optional browser runner.

```sh
python -m pip install playwright==1.62.0
python -m playwright install --only-shell chromium
python scripts/browser_test.py
```

[GitHub Actions](.github/workflows/ci.yml) is configured to run lint, tests, the evaluation gates, the React build, browser checks and a Docker Compose smoke test on pushes and pull requests.

The [browser workflow](.github/workflows/browser.yml) stages a tested static build on `site-build`. GitHub Pages serves the released version on `gh-pages`. To release a new build after reviewing its tests, fast-forward the publishing branch from an authenticated clone.

```sh
git fetch origin
git push origin refs/remotes/origin/site-build:refs/heads/gh-pages
```

The [public smoke test](.github/workflows/pages-smoke.yml) uses a fresh browser context and a synthetic PDF to verify the deployed site without signing in.

## Deployment scope

This capstone targets a **single trusted workspace** with one server process. It includes no per-user document isolation or OCR. Keep the default localhost binding for demos. Configure authentication, TLS, retention and tenant isolation before accepting documents from unrelated users. Review the licenses of PyMuPDF, model weights, fonts and other dependencies before redistribution.
