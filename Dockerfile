FROM node:22-bookworm-slim AS web
WORKDIR /web
COPY web/package*.json ./
RUN npm ci --ignore-scripts --no-fund --no-audit
COPY web/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    HF_HOME=/srv/models HF_HUB_DISABLE_XET=1 HF_HUB_DOWNLOAD_TIMEOUT=120 \
    TOKENIZERS_PARALLELISM=false RAG_DB=/srv/data/library.db
WORKDIR /srv
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1=12.2.0-14+deb12u1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 folio \
    && mkdir -p /srv/data /srv/models && chown folio:folio /srv/data /srv/models
COPY requirements.txt constraints.txt ./
RUN pip install --no-cache-dir -c constraints.txt -r requirements.txt && pip check
COPY rag/__init__.py rag/model.py ./rag/
USER folio
RUN python -m rag.model
ENV HF_HUB_OFFLINE=1
COPY rag/ ./rag/
COPY evaluation/ ./evaluation/
COPY --from=web /web/dist ./web/dist
EXPOSE 8000
HEALTHCHECK --interval=20s --timeout=5s --start-period=30s --retries=3 \
  CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/healthz',timeout=3).close()"]
CMD ["python","-m","uvicorn","rag.api:app","--host","0.0.0.0","--port","8000","--workers","1","--no-proxy-headers"]
