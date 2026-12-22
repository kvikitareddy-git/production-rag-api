"""Extract pages separately so overlapping chunks always belong to one page."""

import re
from threading import Lock
import pymupdf

_pdf_lock = Lock()


def read_pages(raw: bytes) -> list[str]:
    if not raw.startswith(b"%PDF-"):
        raise ValueError("Select a PDF with readable text.")
    try:
        # PyMuPDF does not support concurrent calls from different threads.
        with _pdf_lock, pymupdf.open(stream=raw, filetype="pdf") as pdf:
            if pdf.needs_pass:
                raise ValueError("Unlock the PDF before uploading.")
            pages = [
                re.sub(r"\s+", " ", page.get_text(sort=True)).strip() for page in pdf
            ]
    except (pymupdf.FileDataError, RuntimeError) as exc:
        raise ValueError("The PDF could not be read.") from exc
    if not any(pages):
        raise ValueError("No readable text. Use OCR on scanned pages first.")
    return pages


def chunks(pages, tokenizer, size=192, overlap=32):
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
