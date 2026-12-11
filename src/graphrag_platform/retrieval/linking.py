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


def link_entities(graph: Graph, tenant: str, question: str) -> list[dict]:
    rows = graph.read(LINK_CYPHER, query=lucene_escape(question), tenant=tenant)
    return select_mentions(question, rows)
