"""Read an untrusted PDF in a short-lived process with no application credentials."""

import json
import re
import sys

import pymupdf


def extract(raw):
    with pymupdf.open(stream=raw, filetype="pdf") as pdf:
        if pdf.needs_pass:
            raise ValueError("Unlock the PDF before uploading.")
        if len(pdf) > 100:
            raise ValueError("PDFs must be 100 pages or fewer.")
        pages, count = [], 0
        for page in pdf:
            text = re.sub(r"\s+", " ", page.get_text(sort=True)).strip()
            count += len(text)
            if count > 400_000:
                raise ValueError("Split this PDF into smaller documents.")
            pages.append(text)
    if not any(pages):
        raise ValueError("No readable text. Use OCR on scanned pages first.")
    return pages


if __name__ == "__main__":
    if sys.platform.startswith("linux"):
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (768 * 1024**2, 768 * 1024**2))
        resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    try:
        pages = extract(sys.stdin.buffer.read())
    except (pymupdf.FileDataError, RuntimeError, MemoryError):
        print(json.dumps({"error": "The PDF could not be read."}))
    except ValueError as e:
        print(json.dumps({"error": str(e)}))
    else:
        print(json.dumps({"pages": pages}))
