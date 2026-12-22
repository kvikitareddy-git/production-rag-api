"""Export public fixtures and pinned model data for the optional browser build."""

import json
import shutil
from pathlib import Path

from evaluation.handbooks import BOOKS, make_pdf
from rag.documents import chunks, read_pages
from rag.model import ENCODER, RERANKER, Encoder, files

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "web" / "public" / "browser"


def export(target=TARGET):
    target.mkdir(exist_ok=True, parents=True)
    encoder = Encoder()
    vocab = encoder.splitter.get_vocab()
    for name, spec in [("encoder", ENCODER), ("rerank", RERANKER)]:
        tokenizer, weights = files(spec)
        model = json.loads(Path(tokenizer).read_text())["model"]
        if model["type"] != "WordPiece" or model["vocab"] != vocab:
            raise ValueError("The browser version expects a shared BERT vocabulary.")
        shutil.copyfile(weights, target / f"{name}.onnx")
    (target / "vocab.json").write_text(json.dumps(vocab, sort_keys=True))
    shutil.copyfile(ROOT / "evaluation/results.json", target / "results.json")
    library = []
    for filename in BOOKS:
        pages = read_pages(make_pdf(filename))
        passages = list(chunks(pages, encoder.splitter))
        vectors = encoder.embed([text for _, text in passages])
        library.append(
            {
                "filename": filename,
                "pages": len(pages),
                "passages": [
                    {"page": p, "text": t, "vector": [round(float(x), 7) for x in v]}
                    for (p, t), v in zip(passages, vectors, strict=True)
                ],
            }
        )
    (target / "samples.json").write_text(json.dumps(library, separators=(",", ":")))


if __name__ == "__main__":
    export()
