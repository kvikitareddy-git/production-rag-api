"""Pinned CPU-only MiniLM inference. Model downloads stay in the Hugging Face cache."""

import numpy as np
import onnxruntime as ort
from huggingface_hub import hf_hub_download
from tokenizers import Tokenizer

ENCODER = ("Xenova/all-MiniLM-L6-v2", "751bff37182d3f1213fa05d7196b954e230abad9")


RERANKER = ("Xenova/ms-marco-MiniLM-L-6-v2", "a09144355adeed5f58c8ed011d209bf8ee5a1fec")


def files(spec):
    name, revision = spec
    return [
        hf_hub_download(name, file, revision=revision)
        for file in ("tokenizer.json", "onnx/model_quantized.onnx")
    ]


class Transformer:
    def __init__(self, spec, max_length):
        tokenizer, weights = files(spec)
        self.tokenizer = Tokenizer.from_file(tokenizer)
        self.tokenizer.enable_truncation(max_length=max_length)
        self.tokenizer.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            weights, options, providers=["CPUExecutionProvider"]
        )

    def infer(self, texts):
        batch = self.tokenizer.encode_batch(texts)
        args = {
            name: np.asarray([getattr(item, attr) for item in batch], dtype=np.int64)
            for name, attr in (
                ("input_ids", "ids"),
                ("attention_mask", "attention_mask"),
                ("token_type_ids", "type_ids"),
            )
        }
        outputs = self.session.run(
            None, {x.name: args[x.name] for x in self.session.get_inputs()}
        )
        return outputs[0], args["attention_mask"]


class Encoder(Transformer):
    def __init__(self):
        super().__init__(ENCODER, 256)
        self.splitter = Tokenizer.from_file(files(ENCODER)[0])
        self.splitter.no_truncation()
        self.splitter.no_padding()

    def embed(self, texts):
        vectors = []
        for start in range(0, len(texts), 12):
            hidden, mask = self.infer(texts[start : start + 12])
            pooled = (hidden * mask[..., None]).sum(axis=1)
            normalized = pooled / np.maximum(
                np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12
            )
            vectors.append(normalized.astype(np.float32))
        return np.vstack(vectors)


class CrossEncoder(Transformer):
    """Joint attention across the question and each shortlisted passage."""

    def __init__(self):
        super().__init__(RERANKER, 512)

    def score(self, question, passages):
        logits = []
        for start in range(0, len(passages), 8):
            pairs = [(question, text) for text in passages[start : start + 8]]
            output, _ = self.infer(pairs)
            logits.extend(output.reshape(-1).tolist())
        return logits


if __name__ == "__main__":
    files(ENCODER)
    files(RERANKER)
