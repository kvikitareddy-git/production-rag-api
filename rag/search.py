from dataclasses import asdict

import numpy as np


class Search:
    def __init__(self, library, document_id=None):
        self.encoder = library.encoder
        self.passages, self.vectors = library.snapshot(document_id)

    def retrieve(self, question, k=5):
        if not self.passages:
            return []
        scores = self.vectors @ self.encoder.embed([question])[0]
        return [
            {**asdict(self.passages[i]), "cosine": round(float(scores[i]), 5)}
            for i in np.argsort(-scores, kind="stable")[:k]
        ]
