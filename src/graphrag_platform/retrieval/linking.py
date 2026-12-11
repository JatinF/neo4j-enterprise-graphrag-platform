"""Entity linking: full-text candidate generation + exact word-boundary verification."""

from __future__ import annotations

import re

from ..db import Graph
from ..models import canonicalize
from .base import lucene_escape

LINK_CYPHER = """
CALL db.index.fulltext.queryNodes('entity_names', $query, {limit: 100}) YIELD node, score
WHERE node.tenant_id = $tenant
RETURN node.id AS id, node.name AS name, node.canonical_name AS canonical_name,
       node.entity_type AS label, score
"""


def select_mentions(question: str, candidates: list[dict]) -> list[dict]:
    """Keep candidates whose canonical name occurs in the question as whole words;
    prefer longer names and drop candidates nested inside a longer accepted match."""
    q = canonicalize(question)
    found = []
    for c in sorted(candidates, key=lambda c: -len(c["canonical_name"] or "")):
        name = c["canonical_name"] or canonicalize(c["name"])
        if not name:
            continue
        m = re.search(rf"(?<![\w-]){re.escape(name)}(?![\w-])", q)
        if not m:
            continue
        span = (m.start(), m.end())
        if any(s[0] <= span[0] and span[1] <= s[1] for s in (f["_span"] for f in found)):
            continue
        found.append({**c, "_span": span})
    for f in found:
        f.pop("_span")
    return found


EXACT_CYPHER = """
MATCH (node:Entity {tenant_id: $tenant}) WHERE node.canonical_name IN $grams
RETURN node.id AS id, node.name AS name, node.canonical_name AS canonical_name,
       node.entity_type AS label, 10.0 AS score
"""


def ngrams(text: str, max_n: int = 8) -> list[str]:
    toks = canonicalize(text).split()
    return sorted({" ".join(toks[i:i + n]) for n in range(1, max_n + 1) for i in range(len(toks) - n + 1)})


def link_entities(graph: Graph, tenant: str, question: str) -> list[dict]:
    """Exact n-gram lookup on the (tenant_id, canonical_name) index first (precise even when
    generic words such as 'medication' match thousands of names), then full-text candidates
    for fuzzy recall. Both pass through word-boundary verification."""
    exact = graph.read(EXACT_CYPHER, tenant=tenant, grams=ngrams(question))
    fuzzy = graph.read(LINK_CYPHER, query=lucene_escape(question), tenant=tenant)
    seen, rows = set(), []
    for r in exact + fuzzy:
        if r["id"] not in seen:
            seen.add(r["id"])
            rows.append(r)
    return select_mentions(question, rows)
