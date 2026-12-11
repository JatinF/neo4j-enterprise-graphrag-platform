"""Graph Data Science enrichment: PageRank, Leiden communities, community summaries,
and R5 global (community) search. Requires the GDS plugin (or Aura Graph Analytics)."""

from __future__ import annotations

import time
from collections import Counter

from .db import Graph
from .embeddings import Embedder
from .llm import LLM, NoLLM
from .ontology import DOMAINS
from .retrieval.base import Item, RetrievalResult, RetrievedChunk

PROJECT = """
MATCH (s:Entity {tenant_id: $tenant})-[r]->(t:Entity {tenant_id: $tenant})
WHERE type(r) IN $types
WITH gds.graph.project($name, s, t, {}, {undirectedRelationshipTypes: ['*']}) AS g
RETURN g.graphName AS name, g.nodeCount AS nodes, g.relationshipCount AS rels
"""


def gds_available(graph: Graph) -> bool:
    try:
        graph.read("RETURN gds.version() AS v")
        return True
    except Exception:
        return False


def enrich(graph: Graph, domain: str, tenant: str) -> dict:
    name = f"graphrag-{tenant}"
    types = sorted({r.name for r in DOMAINS[domain].relationships})
    graph.write("CALL gds.graph.drop($name, false) YIELD graphName RETURN graphName", name=name)
    proj = graph.write(PROJECT, tenant=tenant, types=types, name=name)[0]
    pr = graph.write("CALL gds.pageRank.write($name, {writeProperty: 'pagerank'}) "
                     "YIELD nodePropertiesWritten, ranIterations RETURN *", name=name)[0]
    ld = graph.write("CALL gds.leiden.write($name, {writeProperty: 'community_id', randomSeed: 42}) "
                     "YIELD communityCount, modularity RETURN *", name=name)[0]
    graph.write("CALL gds.graph.drop($name) YIELD graphName RETURN graphName", name=name)
    return {"projection": proj, "pagerank": pr, "leiden": ld}


def summarize_communities(graph: Graph, embedder: Embedder, tenant: str, llm: LLM | None = None,
                          min_size: int = 3) -> int:
    llm = llm or NoLLM()
    rows = graph.read("""
MATCH (e:Entity {tenant_id: $tenant}) WHERE e.community_id IS NOT NULL
WITH e.community_id AS cid, e ORDER BY coalesce(e.pagerank, 0) DESC
WITH cid, collect({id: e.id, name: e.name, type: e.entity_type}) AS members
WHERE size(members) >= $min
RETURN cid, members
""", tenant=tenant, min=min_size, timeout=60)
    graph.write("MATCH (c:Community {tenant_id: $tenant}) DETACH DELETE c", tenant=tenant)
    batch = []
    for r in rows:
        members = r["members"]
        types = Counter(m["type"] for m in members)
        top = ", ".join(m["name"] for m in members[:10])
        summary = (f"Community of {len(members)} entities "
                   f"({', '.join(f'{n} {t}' for t, n in types.most_common(4))}). Most central: {top}.")
        if not isinstance(llm, NoLLM):
            try:
                summary = llm.complete("Summarise this knowledge-graph community in 3 sentences.", summary, 200)
            except Exception:
                pass
        batch.append({"id": f"{tenant}-c{r['cid']}", "cid": r["cid"], "summary": summary,
                      "size": len(members), "members": [m["id"] for m in members]})
    vecs = embedder.embed([b["summary"] for b in batch]) if batch else []
    for b, v in zip(batch, vecs, strict=True):
        b["embedding"] = v
    graph.write_batches("""
UNWIND $rows AS r
MERGE (c:Community {tenant_id: $tenant, id: r.id})
SET c.level = 0, c.size = r.size, c.summary = r.summary, c.summary_embedding = r.embedding
WITH c, r UNWIND r.members AS mid
MATCH (e:Entity {tenant_id: $tenant, id: mid})
MERGE (e)-[:IN_COMMUNITY]->(c)
""", batch, 200, tenant=tenant)
    return len(batch)


GLOBAL_CYPHER = """
CALL db.index.vector.queryNodes('community_summary_embedding', $fetch, $vector) YIELD node AS c, score
WHERE c.tenant_id = $tenant
RETURN c.id AS id, c.summary AS summary, c.size AS size, score
ORDER BY score DESC LIMIT $k
"""


class GlobalRetriever:
    """R5: answer thematic questions from community summaries (map step; reduce is the LLM)."""

    name = "global_community"

    def __init__(self, graph: Graph, embedder: Embedder, k: int = 5):
        self.graph, self.embedder, self.k = graph, embedder, k

    def retrieve(self, question: str, tenant: str, target_label: str | None = None) -> RetrievalResult:
        t0 = time.perf_counter()
        vec = self.embedder.embed([question])[0]
        rows = self.graph.read(GLOBAL_CYPHER, vector=vec, tenant=tenant, k=self.k, fetch=self.k * 20)
        chunks = [RetrievedChunk(r["id"], r["id"], r["summary"], float(r["score"])) for r in rows]
        items = [Item(r["id"], "Community", r["summary"][:80], float(r["score"])) for r in rows]
        return RetrievalResult(self.name, items, chunks, [GLOBAL_CYPHER.strip()],
                               latency_ms=(time.perf_counter() - t0) * 1000)
