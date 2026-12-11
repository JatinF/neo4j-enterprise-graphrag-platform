"""Word-window chunker with overlap (token-approximate, dependency-free)."""

from __future__ import annotations

import hashlib


def chunk_text(text: str, max_words: int = 200, overlap: int = 30) -> list[str]:
    if max_words <= overlap:
        raise ValueError("max_words must exceed overlap")
    words = text.split()
    if not words:
        return []
    if len(words) <= max_words:
        return [" ".join(words)]
    out, step = [], max_words - overlap
    for start in range(0, len(words), step):
        out.append(" ".join(words[start:start + max_words]))
        if start + max_words >= len(words):
            break
    return out


def content_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
