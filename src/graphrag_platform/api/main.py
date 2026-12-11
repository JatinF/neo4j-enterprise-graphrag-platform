"""FastAPI backend: query, Text2Cypher preview, graph exploration, audit, ontology, eval."""

from __future__ import annotations

import json
import time
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, Field

from ..config import Settings, get_settings
from ..embeddings import get_embedder
from ..explain import build_answer, evidence_subgraph
from ..guardrails import GuardrailViolation, check_cypher
from ..llm import get_llm
from ..ontology import DOMAINS, schema_text
from ..retrieval import (
    GraphExpandRetriever,
    HybridRetriever,
    RouterRetriever,
    Text2CypherRetriever,
    VectorRetriever,
)
from ..retrieval.linking import link_entities
from ..retrieval.templates import bind_params, match_template
from ..security import TENANTS, AuditLog, AuthError, Principal, redact, verify_token
from ..telemetry import (
    AUTH_DENIED,
    GROUNDING_FAILURES,
    GUARDRAIL_BLOCKS,
    QUERIES,
    QUERY_LATENCY,
    init_tracing,
    render_all,
    span,
)

RESULTS = next((p for p in (Path(__file__).resolve().parents[3] / "results" / "latest" / "summary.json",
                            Path.cwd() / "results" / "latest" / "summary.json") if p.exists()),
               Path.cwd() / "results" / "latest" / "summary.json")
METRICS: Counter = Counter()
LATENCY: Counter = Counter()

app = FastAPI(title="Neo4j Enterprise GraphRAG Platform", version="0.1.0")
init_tracing(app)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173"], allow_methods=["*"],
                   allow_headers=["*"])


@lru_cache
def settings() -> Settings:
    return get_settings()


@lru_cache
def graph():
    from ..db import Graph

    return Graph(settings())


@lru_cache
def embedder():
    s = settings()
    return get_embedder(s.embed_provider, s.embed_dim)


@lru_cache
def llm():
    s = settings()
    return get_llm(s.llm_provider, s.llm_model)


@lru_cache
def audit() -> AuditLog:
    return AuditLog(settings().audit_log_path)


def principal(authorization: str | None = Header(default=None)) -> Principal:
    s = settings()
    if s.auth_disabled:
        return Principal("anonymous-dev", "admin", tuple(TENANTS.values()))
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(401, "missing bearer token")
    try:
        return verify_token(s.jwt_secret, authorization.split(" ", 1)[1])
    except AuthError as e:
        raise HTTPException(401, str(e)) from e


def require_domain(p: Principal, domain: str) -> str:
    if domain not in DOMAINS:
        raise HTTPException(404, f"unknown domain {domain}")
    if not p.can_domain(domain):
        audit().record(p, "access_denied", domain=domain)
        AUTH_DENIED.inc(role=p.role, domain=domain)
        raise HTTPException(403, f"role {p.role} may not access {domain}")
    return TENANTS[domain]


class QueryRequest(BaseModel):
    domain: Literal["healthcare", "finance"]
    question: str = Field(min_length=3, max_length=1000)
    strategy: Literal["auto", "vector", "hybrid", "graph_expand", "text2cypher"] = "auto"
    target_label: str | None = None


class CypherRequest(BaseModel):
    domain: Literal["healthcare", "finance"]
    question: str = Field(min_length=3, max_length=1000)


class ValidateRequest(BaseModel):
    cypher: str = Field(min_length=1, max_length=20000)


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}


@app.get("/readyz")
def readyz() -> dict:
    try:
        graph().verify()
    except Exception as e:
        raise HTTPException(503, f"neo4j unavailable: {type(e).__name__}") from e
    return {"status": "ready"}


@app.get("/metrics", response_class=PlainTextResponse)
def metrics() -> str:
    lines = [render_all().rstrip("\n")]
    lines += ["# TYPE graphrag_requests_total counter"]
    lines += [f'graphrag_requests_total{{key="{k}"}} {v}' for k, v in sorted(METRICS.items())]
    lines.append("# TYPE graphrag_latency_ms_sum counter")
    lines += [f'graphrag_latency_ms_sum{{key="{k}"}} {v:.1f}' for k, v in sorted(LATENCY.items())]
    return "\n".join(lines) + "\n"


def _retriever(strategy: str, domain: str):
    g, e = graph(), embedder()
    if strategy == "vector":
        return VectorRetriever(g, e)
    if strategy == "hybrid":
        return HybridRetriever(g, e)
    if strategy == "graph_expand":
        return GraphExpandRetriever(g, e, domain)
    if strategy == "text2cypher":
        return Text2CypherRetriever(g, domain, llm(), settings().max_rows)
    return RouterRetriever(g, e, domain, llm())


@app.post("/v1/query")
def query(req: QueryRequest, p: Principal = Depends(principal)) -> dict:
    tenant = require_domain(p, req.domain)
    if req.strategy == "text2cypher" and not p.can("text2cypher"):
        raise HTTPException(403, "role may not use text2cypher")
    t0 = time.perf_counter()
    target = req.target_label
    if target is None:
        tpl = match_template(req.question, req.domain)
        target = tpl.target_label if tpl else None
    try:
        with span("graphrag.retrieve", strategy=req.strategy, domain=req.domain, role=p.role):
            res = _retriever(req.strategy, req.domain).retrieve(req.question, tenant, target)
    except GuardrailViolation as e:
        GUARDRAIL_BLOCKS.inc(code=e.code)
        audit().record(p, "query_blocked", domain=req.domain, question=req.question, code=e.code)
        raise HTTPException(400, str(e)) from e
    with span("graphrag.explain", results=len(res.items)):
        answer = build_answer(graph(), tenant, req.question, res, llm())
    ms = (time.perf_counter() - t0) * 1000
    QUERY_LATENCY.observe(ms, strategy=res.strategy, domain=req.domain)
    QUERIES.inc(strategy=res.strategy, domain=req.domain, outcome="answered" if res.items else "empty")
    for code in res.guardrail_codes:
        GUARDRAIL_BLOCKS.inc(code=code)
    if answer["claims"] and answer["groundedness"] < 1:
        GROUNDING_FAILURES.inc(domain=req.domain)
    METRICS[f"query:{res.strategy}"] += 1
    LATENCY[f"query:{res.strategy}"] += ms
    answer["audit_id"] = audit().record(p, "query", domain=req.domain, question=req.question,
                                        strategy=res.strategy, cypher=res.cypher, results=len(res.items),
                                        latency_ms=round(ms, 1))
    return redact(answer, p, req.domain)


@app.post("/v1/cypher/generate")
def cypher_generate(req: CypherRequest, p: Principal = Depends(principal)) -> dict:
    tenant = require_domain(p, req.domain)
    if not p.can("text2cypher"):
        raise HTTPException(403, "role may not use text2cypher")
    linked = link_entities(graph(), tenant, req.question)
    tpl = match_template(req.question, req.domain)
    params = bind_params(tpl, linked) if tpl else None
    if tpl and params is not None:
        guarded = check_cypher(tpl.cypher)
        out = {"source": "template", "intent": tpl.intent, "cypher": guarded.cypher, "params": params,
               "warnings": guarded.warnings}
    else:
        t2c = Text2CypherRetriever(graph(), req.domain, llm())
        out = {"source": "llm_prompt", "prompt": t2c.build_prompt(req.question, linked), "cypher": None}
    audit().record(p, "cypher_generate", domain=req.domain, question=req.question, result=out.get("cypher"))
    return out


@app.post("/v1/cypher/validate")
def cypher_validate(req: ValidateRequest, p: Principal = Depends(principal)) -> dict:
    try:
        g = check_cypher(req.cypher)
        return {"allowed": True, "cypher": g.cypher, "warnings": g.warnings}
    except GuardrailViolation as e:
        audit().record(p, "cypher_rejected", code=e.code)
        return {"allowed": False, "code": e.code, "reason": str(e)}


@app.get("/v1/graph/subgraph")
def subgraph(domain: str, ids: list[str] = Query(...), p: Principal = Depends(principal)) -> dict:
    tenant = require_domain(p, domain)
    return redact(evidence_subgraph(graph(), tenant, ids[:200]), p, domain)


@app.get("/v1/entities/{domain}/{entity_id}")
def entity(domain: str, entity_id: str, p: Principal = Depends(principal)) -> dict:
    tenant = require_domain(p, domain)
    rows = graph().read("""
MATCH (e:Entity {tenant_id: $tenant, id: $id})
OPTIONAL MATCH (e)-[r]-(n:Entity {tenant_id: $tenant})
WITH e, collect({type: type(r), outgoing: startNode(r) = e, id: n.id, name: n.name, label: n.entity_type})[..50] AS nb
RETURN properties(e) AS entity, nb AS neighbours
""", tenant=tenant, id=entity_id)
    if not rows:
        raise HTTPException(404, "entity not found")
    audit().record(p, "entity_view", domain=domain, entity_id=entity_id)
    return redact(rows[0], p, domain)


@app.get("/v1/ontology/{domain}")
def ontology(domain: str, p: Principal = Depends(principal)) -> dict:
    require_domain(p, domain)
    d = DOMAINS[domain]
    return {"domain": domain, "classes": d.classes,
            "relationships": [r.__dict__ for r in d.relationships], "schema_text": schema_text(domain)}


@app.get("/v1/admin/audit")
def audit_log(n: int = 100, p: Principal = Depends(principal)) -> list[dict]:
    if not p.can("audit"):
        raise HTTPException(403, "auditor role required")
    return audit().tail(min(n, 1000))


@app.get("/v1/eval/latest")
def eval_latest(p: Principal = Depends(principal)) -> dict:
    if not RESULTS.exists():
        raise HTTPException(404, "no benchmark results yet; run `graphrag benchmark`")
    return json.loads(RESULTS.read_text(encoding="utf-8"))
