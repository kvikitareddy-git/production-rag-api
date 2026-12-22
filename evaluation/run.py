"""python -m evaluation.run --check --output evaluation/results.json"""

import argparse
import csv
import json
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np

from rag.answer import answer
from rag.documents import DEFAULT_SIZE
from rag.model import CrossEncoder, Encoder
from rag.search import Search
from rag.store import Library
from .handbooks import BOOKS, make_pdf

ROOT = Path(__file__).parent
SIZES = (64, 112, 192)
MODES = ("vector", "hybrid", "rerank")


def examples():
    with (ROOT / "questions.csv").open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def correct_source(item, row):
    return item["filename"] == row["filename"] and item["page"] == int(row["page"])


def evaluate(search, rows, mode, size):
    times, ranks, passed, refusals, faithful, misses = [], [], [], [], [], []
    pipeline_times, lower_ranks = [], []
    for row in rows:
        q, expected = row["question"], row["expected"]
        start = perf_counter()
        hits = search.retrieve(q, mode=mode)
        times.append((perf_counter() - start) * 1000)
        result = answer(q, hits, search.reranker if mode == "rerank" else None)
        pipeline_times.append((perf_counter() - start) * 1000)
        if not expected:
            refusals.append(result["abstained"])
            if not result["abstained"]:
                misses.append(
                    {"question": q, "expected": "refusal", "actual": result["answer"]}
                )
            continue
        rank = next(
            (
                i
                for i, h in enumerate(hits, 1)
                if correct_source(h, row)
                and expected.casefold() in h["text"].casefold()
            ),
            0,
        )
        ranks.append(rank)
        if rank != 1:
            lower_ranks.append({"question": q, "rank": rank})
        cites = result["citations"]
        if cites:
            faithful.append(
                any(
                    h["id"] == cites[0]["id"] and result["answer"] in h["text"]
                    for h in hits
                )
            )
        ok = (
            bool(cites)
            and correct_source(cites[0], row)
            and expected.casefold() in result["answer"].casefold()
        )
        passed.append(ok)
        if not ok or not rank:
            misses.append(
                {
                    "question": q,
                    "expected": expected,
                    "actual": result["answer"],
                    "rank": rank,
                }
            )
    return {
        "mode": mode,
        "size": size,
        "chunks": len(search.passages),
        "recall5": round(mean(bool(r) for r in ranks), 4),
        "mrr5": round(mean(1 / r if r else 0 for r in ranks), 4),
        "answer_accuracy": round(mean(passed), 4),
        "refusal_accuracy": round(mean(refusals), 4),
        "quote_support": round(mean(faithful), 4) if faithful else 0,
        "p95_ms": round(float(np.percentile(times, 95)), 2),
        "mean_ms": round(mean(times), 2),
        "pipeline_p95_ms": round(float(np.percentile(pipeline_times, 95)), 2),
        "outside_first": lower_ranks,
        "misses": misses,
    }


def benchmark():
    encoder, reranker = Encoder(), CrossEncoder()
    rows = examples()
    report = {
        "answerable": sum(bool(q["expected"]) for q in rows),
        "unanswerable": sum(not q["expected"] for q in rows),
        "runs": [],
    }
    with TemporaryDirectory() as directory:
        for size in SIZES:
            library = Library(Path(directory) / f"{size}.db", encoder)
            for name in BOOKS:
                library.add(name, make_pdf(name), size=size)
            search = Search(library, reranker=reranker)
            search.retrieve("Warm the models", mode="rerank")
            for mode in MODES:
                run = evaluate(search, rows, mode, size)
                print(
                    {
                        k: v
                        for k, v in run.items()
                        if k not in ("misses", "outside_first")
                    },
                    flush=True,
                )
                report["runs"].append(run)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    report = benchmark()
    if args.output:
        args.output.write_text(json.dumps(report, indent=2) + "\n")
    if args.check:
        default = next(
            r
            for r in report["runs"]
            if r["size"] == DEFAULT_SIZE and r["mode"] == "rerank"
        )
        if (
            default["recall5"] < 0.98
            or default["mrr5"] < 0.94
            or default["pipeline_p95_ms"] > 2000
            or default["answer_accuracy"] < 0.94
            or default["refusal_accuracy"] < 0.875
            or default["quote_support"] < 1
        ):
            raise SystemExit(
                "The default pipeline missed a quality or latency threshold."
            )
