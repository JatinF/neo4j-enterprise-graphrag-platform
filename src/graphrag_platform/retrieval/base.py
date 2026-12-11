from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Any

_LUCENE_SPECIAL = re.compile(r'([+\-!(){}\[\]^"~*?:\\/]|&&|\|\|)')


def lucene_escape(text: str) -> str:
    return _LUCENE_SPECIAL.sub(r"\\\1", text)


@dataclass
class Item:
    id: str
    label: str
    name: str
    score: float = 1.0
    evidence: list[str] = field(default_factory=list)


@dataclass
class RetrievedChunk:
    chunk_id: str
    document_id: str
    text: str
    score: float
    mentions: list[dict] = field(default_factory=list)


@dataclass
class RetrievalResult:
    strategy: str
    items: list[Item] = field(default_factory=list)
    chunks: list[RetrievedChunk] = field(default_factory=list)
    cypher: list[str] = field(default_factory=list)
    intent: str | None = None
    linked_entities: list[dict] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    latency_ms: float = 0.0
    attempts: int = 0
    guardrail_codes: list[str] = field(default_factory=list)

    def ids(self, label: str | None = None) -> list[str]:
        return [i.id for i in self.items if label is None or i.label == label]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def items_from_chunks(chunks: list[RetrievedChunk], label: str | None) -> list[Item]:
    """Conventional-RAG answer set: entities mentioned in the retrieved context."""
    best: dict[str, Item] = {}
    for c in chunks:
        for m in c.mentions:
            if not m or m.get("id") is None:
                continue
            if label and m.get("label") != label:
                continue
            cur = best.get(m["id"])
            if cur is None or c.score > cur.score:
                best[m["id"]] = Item(m["id"], m["label"], m["name"], c.score, [c.chunk_id])
    return sorted(best.values(), key=lambda i: -i.score)
