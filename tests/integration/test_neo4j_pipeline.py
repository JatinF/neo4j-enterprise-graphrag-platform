"""End-to-end against a real Neo4j (CI service container or `docker compose up neo4j`)."""

import os

import pytest
from neo4j.exceptions import ConstraintError

pytestmark = pytest.mark.integration

if not os.environ.get("NEO4J_URI"):
    pytest.skip("NEO4J_URI not set", allow_module_level=True)

from graphrag_platform.datagen import generate_finance, generate_healthcare  # noqa: E402
from graphrag_platform.db import Graph  # noqa: E402
from graphrag_platform.embeddings import HashingEmbedder  # noqa: E402
from graphrag_platform.eval.benchmark import run_benchmark  # noqa: E402
from graphrag_platform.explain import build_answer  # noqa: E402
from graphrag_platform.guardrails import check_plan  # noqa: E402
from graphrag_platform.ingestion.writer import write_dataset  # noqa: E402
from graphrag_platform.migrate import migrate  # noqa: E402
from graphrag_platform.retrieval import RouterRetriever, Text2CypherRetriever  # noqa: E402
from graphrag_platform.retrieval.templates import TEMPLATES  # noqa: E402


@pytest.fixture(scope="module")
def env():
    g = Graph()
    g.verify()
    g.write("MATCH (n) WHERE n.tenant_id IN ['hc-it', 'fin-it'] DETACH DELETE n")
    migrate(g)
    emb = HashingEmbedder(g.settings.embed_dim)
    hc = generate_healthcare(scale=0.3, tenant_id="hc-it")
    fin = generate_finance(scale=0.3, tenant_id="fin-it")
    write_dataset(g, hc, emb)
    write_dataset(g, fin, emb)
    yield g, emb, hc, fin
    g.write("MATCH (n) WHERE n.tenant_id IN ['hc-it', 'fin-it'] DETACH DELETE n")
    g.close()


def test_schema_online(env):
    g = env[0]
    idx = {r["name"]: r["state"] for r in g.read("SHOW INDEXES YIELD name, state RETURN name, state")}
    for name in ("chunk_embedding", "entity_embedding", "chunk_text", "entity_names", "entity_name"):
        assert idx[name] == "ONLINE"
    cons = {r["name"] for r in g.read("SHOW CONSTRAINTS YIELD name RETURN name")}
    assert {"chunk_identity", "document_identity"} <= cons or {"chunk_key", "document_key"} <= cons


def test_duplicate_identity_rejected(env):
    g = env[0]
    g.write("MERGE (:Chunk {tenant_id: 'fin-it', id: 'dup-1'})")
    with pytest.raises(ConstraintError):
        g.write("CREATE (:Chunk {tenant_id: 'fin-it', id: 'dup-1'})")


def test_ingestion_idempotent(env):
    g, emb, hc, _ = env
    before = g.read("MATCH (n {tenant_id:'hc-it'}) RETURN count(n) AS n")[0]["n"]
    write_dataset(g, hc, emb)
    after = g.read("MATCH (n {tenant_id:'hc-it'}) RETURN count(n) AS n")[0]["n"]
    assert before == after - 1  # only the new :PipelineRun node is added


def test_tenant_isolation(env):
    g, _, hc, _ = env
    q = hc.questions[0]
    res = Text2CypherRetriever(g, "healthcare").retrieve(q.question, "fin-it", q.target_label)
    assert res.items == []


def test_templates_have_safe_plans(env):
    g = env[0]
    for t in TEMPLATES:
        params = {p: "x" for p in t.params}
        check_plan(g.explain(t.cypher, tenant="hc-it", **params))


def test_text2cypher_exact_on_generated_questions(env):
    g, _, hc, fin = env
    for ds in (hc, fin):
        r = Text2CypherRetriever(g, ds.domain)
        for q in ds.questions:
            res = r.retrieve(q.question, ds.tenant_id, q.target_label)
            assert sorted(res.ids(q.target_label)) == q.gold, (q.question, res.warnings)


def test_answer_has_citations_and_subgraph(env):
    g, emb, _, fin = env
    q = next(q for q in fin.questions if q.intent == "alert_evidence")
    res = RouterRetriever(g, emb, "finance").retrieve(q.question, fin.tenant_id, q.target_label)
    ans = build_answer(g, fin.tenant_id, q.question, res)
    assert ans["citations"] and ans["evidence_subgraph"]["nodes"] and ans["groundedness"] == 1.0


def test_benchmark_graphrag_beats_vector_on_multi_hop(env):
    g, emb, hc, fin = env
    out = run_benchmark(g, emb, [hc, fin])
    assert out["errors"] == 0
    cat = out["by_category"]
    assert cat["graphrag_router|multi_hop"]["f1"] > cat["vector_rag|multi_hop"]["f1"]


def test_linker_exact_at_full_scale_names(env):
    """Generic words ('medication', 'study') must not crowd out the linked entity."""
    g, _, hc, _ = env
    from graphrag_platform.retrieval.linking import link_entities

    for q in hc.questions:
        ids = {e["id"] for e in link_entities(g, hc.tenant_id, q.question)}
        assert set(q.params.values()) <= ids, q.question
