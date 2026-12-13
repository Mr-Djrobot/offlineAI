"""Optional offline sentence encoder with pinned, pre-provisioned data files."""

import hashlib
import os
from functools import lru_cache
from pathlib import Path
from threading import Lock

HASHES = {
    "model.onnx": "afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1",
    "tokenizer.json": "da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0",
}
lock = Lock()


@lru_cache(maxsize=1)
def load():
    if not os.getenv("AEGIS_ENCODER"):
        return None
    import onnxruntime as ort
    from tokenizers import Tokenizer

    root = Path(os.environ["AEGIS_ENCODER"])
    for name, digest in HASHES.items():
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != digest:
            raise RuntimeError("Unexpected local encoder checksum")
    tokenizer = Tokenizer.from_file(str(root / "tokenizer.json"))
    tokenizer.enable_padding()
    tokenizer.enable_truncation(max_length=192)
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    return tokenizer, ort.InferenceSession(
        str(root / "model.onnx"), options, providers=["CPUExecutionProvider"]
    )


def scores(query, texts):
    if not texts or not load():
        return [0.0] * len(texts)
    vectors = embed([query, *texts])
    return [float(v @ vectors[0]) for v in vectors[1:]]


def embed(inputs):
    import numpy as np

    tok, model = load()
    vectors = []
    with lock:
        for i in range(0, len(inputs), 16):
            encoded = tok.encode_batch(inputs[i : i + 16])
            ids = np.asarray([e.ids for e in encoded], dtype=np.int64)
            mask = np.asarray([e.attention_mask for e in encoded], dtype=np.int64)
            embeddings = model.run(
                None,
                {
                    "input_ids": ids,
                    "attention_mask": mask,
                    "token_type_ids": np.zeros_like(ids),
                },
            )[0]
            pooled = (embeddings * mask[:, :, None]).sum(axis=1)
            vectors.extend(
                pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-9)
            )
    return vectors
