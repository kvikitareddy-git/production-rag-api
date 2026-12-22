"""Extract pages separately so overlapping chunks always belong to one page."""

import json
import os
from pathlib import Path
import subprocess
import sys

MAX_PDF = 10 * 1024 * 1024
DEFAULT_SIZE = 64


def read_pages(raw: bytes) -> list[str]:
    if len(raw) > MAX_PDF:
        raise ValueError("Choose a PDF up to 10 MiB.")
    if not raw.startswith(b"%PDF-"):
        raise ValueError("Select a PDF with readable text.")
    worker = Path(__file__).with_name("pdf_worker.py")
    try:
        result = subprocess.run(
            [sys.executable, "-I", str(worker)],
            input=raw,
            capture_output=True,
            check=True,
            timeout=15,
            env={
                key: os.environ[key]
                for key in ("PATH", "SYSTEMROOT", "WINDIR", "TEMP")
                if key in os.environ
            },
        )
        data = json.loads(result.stdout)
    except (subprocess.SubprocessError, json.JSONDecodeError) as e:
        raise ValueError(
            "The PDF could not be decoded within the resource limits."
        ) from e
    if "error" in data:
        raise ValueError(data["error"])
    return data["pages"]


def chunks(pages, tokenizer, size=DEFAULT_SIZE, overlap=32):
    """Slice offsets in the source text, preserving case, punctuation and page numbers."""
    if not 0 <= overlap < size <= 254:
        raise ValueError("Chunk size must fit the encoder and exceed overlap.")
    for number, page in enumerate(pages, 1):
        offsets = tokenizer.encode(page, add_special_tokens=False).offsets
        start = 0
        while start < len(offsets):
            end = min(start + size, len(offsets))
            yield number, page[offsets[start][0] : offsets[end - 1][1]]
            if end == len(offsets):
                break
            start = end - overlap
