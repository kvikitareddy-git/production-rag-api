# How to reproduce the benchmark

Run `python -m evaluation.run --check --output current-results.json` from the repository root. To refresh the dashboard after reviewing the report, use `--output evaluation/results.json`. The runner builds a separate SQLite database in a temporary directory for each chunk size. It does not access workspace documents.

## Protocol

[handbooks.py](../evaluation/handbooks.py) generates three deterministic PDFs. Only the PDF text enters the search index. [questions.csv](../evaluation/questions.csv) contains separate labels. An empty expected value marks an unsupported question. Each run uses the same 58 questions and 32-token overlap. Modes are tested at 64, 112 and 192 WordPiece tokens. The models are warmed once per size. Query embeddings are recomputed for each timing.

| Metric | Meaning |
| --- | --- |
| Recall@5 | Fraction of 50 supported questions with a top-five passage containing the expected text on the correct file and page |
| MRR@5 | Average reciprocal rank of the first such hit, with zero for a miss |
| Answer accuracy | Fraction of 50 answers containing the expected fragment with the correct source and page |
| Refusal accuracy | Fraction of eight unsupported questions where the system abstains |
| Quote support | Fraction of non-abstaining answers on supported questions whose text appears verbatim in the cited hit |
| Retrieval p95 | 95th percentile across 58 timings for query embedding and retrieval, including passage reranking when enabled |
| Pipeline p95 | Same measurement through final local answer selection, including sentence scoring when enabled |

The runner uses case-insensitive substring checks for expected fragments. A quote can be faithfully reproduced and still fail to answer the question. A partial sentence can also pass a fragment check. One regression test explicitly verifies the complete Saffron room answer across overlapping chunks.

## What changed after the first run

The first version of the benchmark found the correct passage but sometimes returned its heading. For example, the model could find the scanner model description without selecting its warranty duration. Comparing individual sentences with the cross-encoder improved the final selection. A second review found one sentence cut off at a chunk boundary. Folio now looks for a longer matching quote on the same file and page, then cites that chunk.

The default configuration must reach 98% Recall@5, 0.94 MRR@5, 94% answer accuracy, 87.5% refusal accuracy, 100% verbatim support and a pipeline p95 at or below 2 seconds. CI writes a new artifact and fails if any threshold is missed. Hardware can affect timing. These thresholds are development checks for this dataset.

For a stronger evaluation, freeze the current parameters, collect unseen real-world PDFs with permission and have a second reviewer label the supporting pages. Include conflicting policies, multi-page reasoning and unsupported questions. Score generated responses separately because the local benchmark measures extractive answers only.
