"""R1 vector, R2 hybrid (vector + full-text with Reciprocal Rank Fusion)."""

from __future__ import annotations

import time

from ..db import Graph
from ..embeddings import Embedder
from .base import RetrievalResult, RetrievedChunk, items_from_chunks, lucene_escape

VECTOR_CYPHER = """
CALL db.index.vector.queryNodes('chunk_embedding', $fetch, $vector) YIELD node AS c, score
WHERE c.tenant_id = $tenant
WITH c, score ORDER BY score DESC LIMIT $k
OPTIONAL MATCH (c)-[:MENTIONS]->(e:Entity)
WITH c, score, collect({id: e.id, label: e.entity_type, name: e.name}) AS mentions
RETURN c.id AS chunk_id, c.document_id AS document_id, c.text AS text, score, mentions
ORDER BY score DESC
"""

FULLTEXT_CYPHER = """
CALL db.index.fulltext.queryNodes('chunk_text', $query, {limit: $fetch}) YIELD node AS c, score
WHERE c.tenant_id = $tenant
WITH c, score ORDER BY score DESC LIMIT $k
OPTIONAL MATCH (c)-[:MENTIONS]->(e:Entity)
WITH c, score, collect({id: e.id, label: e.entity_type, name: e.name}) AS mentions
RETURN c.id AS chunk_id, c.document_id AS document_id, c.text AS text, score, mentions
ORDER BY score DESC
"""


def _chunks(rows: list[dict]) -> list[RetrievedChunk]:
    return [RetrievedChunk(r["chunk_id"], r["document_id"], r["text"], float(r["score"]),
                           [m for m in r["mentions"] if m.get("id")]) for r in rows]


def vector_search(graph: Graph, embedder: Embedder, tenant: str, question: str, k: int = 10) -> list[RetrievedChunk]:
    vec = embedder.embed([question])[0]
    return _chunks(graph.read(VECTOR_CYPHER, vector=vec, tenant=tenant, k=k, fetch=k * 20))


def fulltext_search(graph: Graph, tenant: str, question: str, k: int = 10) -> list[RetrievedChunk]:
    return _chunks(graph.read(FULLTEXT_CYPHER, query=lucene_escape(question), tenant=tenant, k=k, fetch=k * 20))


def rrf(*ranked: list[RetrievedChunk], k: int = 10, c: int = 60) -> list[RetrievedChunk]:
    scores: dict[str, float] = {}
    keep: dict[str, RetrievedChunk] = {}
    for lst in ranked:
        for rank, ch in enumerate(lst):
            scores[ch.chunk_id] = scores.get(ch.chunk_id, 0.0) + 1.0 / (c + rank + 1)
            keep.setdefault(ch.chunk_id, ch)
    out = []
    for cid in sorted(scores, key=lambda x: -scores[x])[:k]:
        ch = keep[cid]
        out.append(RetrievedChunk(ch.chunk_id, ch.document_id, ch.text, scores[cid], ch.mentions))
    return out


class VectorRetriever:
    name = "vector_rag"

    def __init__(self, graph: Graph, embedder: Embedder, k: int = 10):
        self.graph, self.embedder, self.k = graph, embedder, k

    def retrieve(self, question: str, tenant: str, target_label: str | None = None) -> RetrievalResult:
        t0 = time.perf_counter()
        chunks = vector_search(self.graph, self.embedder, tenant, question, self.k)
        return RetrievalResult(self.name, items_from_chunks(chunks, target_label), chunks,
                               cypher=[VECTOR_CYPHER.strip()], latency_ms=(time.perf_counter() - t0) * 1000)


class HybridRetriever:
    name = "hybrid_rag"

    def __init__(self, graph: Graph, embedder: Embedder, k: int = 10):
        self.graph, self.embedder, self.k = graph, embedder, k

    def retrieve(self, question: str, tenant: str, target_label: str | None = None) -> RetrievalResult:
        t0 = time.perf_counter()
        v = vector_search(self.graph, self.embedder, tenant, question, self.k * 2)
        f = fulltext_search(self.graph, tenant, question, self.k * 2)
        chunks = rrf(v, f, k=self.k)
        return RetrievalResult(self.name, items_from_chunks(chunks, target_label), chunks,
                               cypher=[VECTOR_CYPHER.strip(), FULLTEXT_CYPHER.strip()],
                               latency_ms=(time.perf_counter() - t0) * 1000)
