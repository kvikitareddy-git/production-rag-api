# Operation and privacy notes

## Configuration

Compose reads a local `.env` file. Copy [.env.example](../.env.example) to `.env` if you need to change defaults. For a direct Python launch, export variables in the shell. Never commit keys, uploads or database files.

| Variable | Default | Effect |
| --- | --- | --- |
| `RAG_API_KEY` | Empty | Set a long random value to require `X-API-Key` for every `/api/` request. Health, frontend assets and OpenAPI documentation remain public. |
| `ALLOWED_HOSTS` | Local hosts | Comma-separated hostnames. Include 127.0.0.1 for the container health check. |
| `RATE_PER_MINUTE` | 90 | Rolling request limit per client address in one process |
| `RAG_DB` | `data/library.db` | Database path for a direct launch. The container uses `/srv/data/library.db`. |
| `REDIS_URL` | Unset locally | Optional Redis connection. Compose connects over the internal network. |
| `LLM_URL` | Unset | Full OpenAI-compatible Chat Completions endpoint including the route. This enables generated answers. |
| `LLM_MODEL`, `LLM_API_KEY` | Unset | Provider model name and optional bearer token |
| `INPUT_USD_PER_MILLION`, `OUTPUT_USD_PER_MILLION` | Unset | Set both rates to estimate charges from provider usage. |

## Data boundaries

- The default runtime embeds and scores text locally. The container downloads two pinned model revisions at build time. A direct launch downloads missing files when needed. After prefetching, set `HF_HUB_OFFLINE=1` to prevent model downloads.
- Enabling a generator sends the question and retrieved text to the configured endpoint. Use an endpoint you control or have permission to share the data with. The provider must support a JSON-object response. Folio checks the source ID, verbatim quote, numerical consistency and word overlap. These checks cannot establish semantic correctness. Provider errors or failed validation fall back to the local excerpt.
- The service keeps extracted text, filenames, vectors and numerical telemetry in SQLite. Original PDFs are parsed temporarily. The server does not maintain chat history. Browser chat state and the workspace key stay in memory until reload. Local storage and database backups need independent protection.
- Answer caches contain retrieved text and may contain prompts. Entries expire after five minutes. A change to the library rotates the cache namespace and clears local entries. Older Redis entries can remain until expiry. File deletion is a logical delete. It does not securely erase database pages or backups.
- API costs exclude CPU, hosting and storage. Provider calls with no token pricing or missing usage are marked unpriced. The local token display counts WordPieces for the question, passages and excerpt. It is an estimate of text volume.

## Runtime limits

The API allows 10 MiB and 100 pages per PDF, up to 400,000 extracted characters, 1,500 chunks per PDF and 10,000 chunks per workspace. PDF parsing has a 15-second timeout. Linux adds a 768 MiB address-space limit and a 10-second CPU limit for the parser. The parser is a resource-limited subprocess, not a security sandbox. Treat uploaded files as sensitive and isolate the deployment.

Requests have bounded bodies and a 20-second body timeout. Three worker threads serve a maximum of six concurrent or queued processing jobs. Indexing waits up to 90 seconds and each query phase waits up to 25 seconds. A worker that exceeds its deadline may still finish. Check the document list before retrying an upload. Content-based deduplication makes repeat uploads safe.

Run one API worker. Snapshot caches, rate limits and write coordination are process-local. When deploying behind a proxy, preserve the Host header, configure trusted hosts, terminate TLS, disable buffering on the SSE path and apply per-client throttling at the proxy. Docker binds only to 127.0.0.1. Redis has no published port and uses a bounded, nonpersistent cache.

## Monitoring

Analytics uses the latest 500 recorded queries. SQLite retains up to 10,000 query metrics. HTTP counters are cumulative for the database. An in-app warning appears above 2 seconds p95, below 80% helpful ratings after at least five votes, or above 5% HTTP server errors. Errors after a stream starts arrive as a `failed` event and cannot change its HTTP status.

Check `docker compose ps` and `docker compose logs --tail=100 api` if startup fails. For image-only PDFs, run OCR before uploading. If a file is already indexed, identical bytes return the original document and filename. Remove and re-upload earlier development indexes to apply the new default chunk size.
