"""Explainable answers: claim-level citations, evidence subgraph, reasoning paths."""

from __future__ import annotations

from .db import Graph
from .llm import LLM, NoLLM
from .retrieval.base import RetrievalResult

CITATION_CYPHER = """
UNWIND $ids AS eid
MATCH (e:Entity {tenant_id: $tenant, id: eid})<-[:MENTIONS]-(c:Chunk)-[:PART_OF]->(d:Document)
WITH e, c, d ORDER BY c.id
WITH e, collect({chunk_id: c.id, document_id: d.id, title: d.title, uri: d.uri,
                 text: c.text})[..$per] AS cites
RETURN e.id AS entity_id, e.name AS name, cites
"""

SNIPPET_CHARS = 240


def snippet_around(text: str, name: str, width: int = SNIPPET_CHARS) -> str:
    """A window of the chunk that shows the cited entity, not just the chunk's opening."""
    at = text.lower().find(name.lower())
    start = max(0, min(at - width // 3, len(text) - width)) if at >= 0 else 0
    return text[start:start + width]

SUBGRAPH_CYPHER = """
MATCH (a:Entity {tenant_id: $tenant}) WHERE a.id IN $ids
OPTIONAL MATCH (a)-[r]-(b:Entity {tenant_id: $tenant}) WHERE b.id IN $ids AND elementId(a) < elementId(b)
WITH collect(DISTINCT {id: a.id, label: a.entity_type, name: a.name}) AS nodes,
     collect(DISTINCT CASE WHEN r IS NULL THEN NULL
       ELSE {source: startNode(r).id, target: endNode(r).id, type: type(r)} END) AS rels
RETURN nodes, rels
"""


def evidence_subgraph(graph: Graph, tenant: str, ids: list[str]) -> dict:
    if not ids:
        return {"nodes": [], "relationships": []}
    row = graph.read(SUBGRAPH_CYPHER, tenant=tenant, ids=ids)[0]
    return {"nodes": row["nodes"], "relationships": [r for r in row["rels"] if r]}


def citations(graph: Graph, tenant: str, ids: list[str], per_entity: int = 2) -> dict[str, list[dict]]:
    if not ids:
        return {}
    rows = graph.read(CITATION_CYPHER, tenant=tenant, ids=ids, per=per_entity)
    out = {}
    for r in rows:
        out[r["entity_id"]] = [{**{k: v for k, v in c.items() if k != "text"},
                                "snippet": snippet_around(c["text"], r["name"])} for c in r["cites"]]
    return out


def compose_answer(claims: list[dict], total: int) -> str:
    """Answer text written from graph rows: every returned entity, each with its citations."""
    lines = [f"Found {total} result(s):"]
    lines += [f"- {c['text']}" + "".join(f" [{i}]" for i in c["citation_ids"]) for c in claims]
    if total > len(claims):
        lines.append(f"- … and {total - len(claims)} more")
    return "\n".join(lines)


def build_answer(graph: Graph, tenant: str, question: str, res: RetrievalResult,
                 llm: LLM | None = None, max_items: int = 25) -> dict:
    llm = llm or NoLLM()
    items = res.items[:max_items]
    ids = [i.id for i in items]
    evidence_ids = sorted({e for i in items for e in i.evidence if isinstance(e, str) and "-" in e})
    linked_ids = [e["id"] for e in res.linked_entities]
    cites = citations(graph, tenant, ids)
    cite_list, claims = [], []
    for it in items:
        refs = []
        for c in cites.get(it.id, []):
            cid = f"c{len(cite_list) + 1}"
            cite_list.append({"id": cid, **c})
            refs.append(cid)
        claims.append({"text": f"{it.name} ({it.label})", "entity_id": it.id, "citation_ids": refs,
                       "grounded": bool(refs) or bool(it.evidence)})
    if not items:
        answer = "Insufficient evidence in the knowledge graph to answer this question."
    elif res.cypher or isinstance(llm, NoLLM):
        # graph rows are already the answer: a language model can only drop or invent entries
        answer = compose_answer(claims, len(res.items))
    else:
        context = "\n".join(f"[{c['id']}] {c['snippet']}" for c in cite_list[:30])
        answer = llm.complete(
            "Answer only from the provided graph results and citations. Cite as [c1]. "
            "If the evidence is insufficient, say so.",
            f"Question: {question}\nGraph results: {[c['text'] for c in claims]}\nCitations:\n{context}")
    grounded = [c for c in claims if c["grounded"]]
    return {
        "question": question,
        "answer": answer,
        "strategy": res.strategy,
        "intent": res.intent,
        "claims": claims,
        "citations": cite_list,
        "evidence_subgraph": evidence_subgraph(graph, tenant, list(dict.fromkeys(ids + linked_ids + evidence_ids))),
        "cypher": res.cypher,
        "linked_entities": res.linked_entities,
        "warnings": res.warnings,
        "groundedness": round(len(grounded) / len(claims), 3) if claims else 0.0,
        "latency_ms": round(res.latency_ms, 1),
    }
