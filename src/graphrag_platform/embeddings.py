"""Embedding providers.

`hashing` is deterministic and dependency-free (feature hashing of unigrams + bigrams).
It makes CI and the benchmark fully reproducible with no model download. Swap in
`sentence-transformers` or a hosted API via EMBED_PROVIDER for real semantic quality;
the vector index dimension must match (EMBED_DIM).
"""

from __future__ import annotations

import hashlib
import math
import re
from typing import Protocol

_TOKEN = re.compile(r"[a-z0-9]+")


class Embedder(Protocol):
    dim: int

    def embed(self, texts: list[str]) -> list[list[float]]: ...


class HashingEmbedder:
    def __init__(self, dim: int = 256):
        self.dim = dim

    def _vec(self, text: str) -> list[float]:
        toks = _TOKEN.findall(text.lower())
        feats = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:], strict=False)]
        v = [0.0] * self.dim
        for f in feats:
            h = int.from_bytes(hashlib.blake2b(f.encode(), digest_size=8).digest(), "little")
            v[h % self.dim] += 1.0 if (h >> 63) & 1 else -1.0
        n = math.sqrt(sum(x * x for x in v)) or 1.0
        return [x / n for x in v]

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]


class SentenceTransformerEmbedder:
    def __init__(self, model: str = "sentence-transformers/all-mpnet-base-v2"):
        from sentence_transformers import SentenceTransformer

        self._m = SentenceTransformer(model)
        self.dim = self._m.get_sentence_embedding_dimension()

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self._m.encode(texts, normalize_embeddings=True, batch_size=64).tolist()


def get_embedder(provider: str = "hashing", dim: int = 256) -> Embedder:
    if provider == "hashing":
        return HashingEmbedder(dim)
    if provider == "sentence-transformers":
        import os

        e = SentenceTransformerEmbedder(os.environ.get("EMBED_MODEL", "sentence-transformers/all-MiniLM-L6-v2"))
        if e.dim != dim:
            raise ValueError(f"EMBED_DIM={dim} but model produces {e.dim}; vector indexes must match")
        return e
    raise ValueError(f"unknown embed provider {provider!r}")


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))
