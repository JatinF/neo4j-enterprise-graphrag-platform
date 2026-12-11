"""Integration tests against a live AuraDB instance.

Skipped unless AURA_URI is set (CI: repository secrets AURA_URI, AURA_USERNAME, AURA_PASSWORD).
Uses an isolated tenant and removes it afterwards.
"""

import os

import pytest

pytestmark = pytest.mark.integration

if not os.environ.get("AURA_URI"):
    pytest.skip("AURA_URI not set", allow_module_level=True)

os.environ["NEO4J_URI"] = os.environ["AURA_URI"]
os.environ["NEO4J_USERNAME"] = os.environ.get("AURA_USERNAME", "neo4j")
os.environ["NEO4J_PASSWORD"] = os.environ["AURA_PASSWORD"]
os.environ.setdefault("NEO4J_EDITION", "aura")

from graphrag_platform.datagen import generate_healthcare  # noqa: E402
from graphrag_platform.db import Graph  # noqa: E402
from graphrag_platform.embeddings import HashingEmbedder  # noqa: E402
from graphrag_platform.ingestion.writer import write_dataset  # noqa: E402
from graphrag_platform.migrate import migrate  # noqa: E402
from graphrag_platform.retrieval import RouterRetriever, Text2CypherRetriever  # noqa: E402

TENANT = "aura-it"


@pytest.fixture(scope="module")
def aura():
    g = Graph()
    g.verify()
    migrate(g)
    g.write("MATCH (n {tenant_id: $t}) DETACH DELETE n", t=TENANT)
    ds = generate_healthcare(scale=0.15, tenant_id=TENANT)
    write_dataset(g, ds, HashingEmbedder(g.settings.embed_dim))
    g.write("CALL db.awaitIndexes(300)")
    yield g, ds
    g.write("MATCH (n {tenant_id: $t}) DETACH DELETE n", t=TENANT)
    g.close()


def test_tls_uri():
    assert os.environ["NEO4J_URI"].startswith("neo4j+s://")


def test_vector_and_fulltext_indexes_online(aura):
    g, _ = aura
    idx = {r["name"]: r["state"] for r in g.read("SHOW INDEXES YIELD name, state RETURN name, state")}
    assert idx.get("chunk_embedding") == "ONLINE" and idx.get("entity_names") == "ONLINE"


def test_text2cypher_exact_on_aura(aura):
    g, ds = aura
    r = Text2CypherRetriever(g, "healthcare")
    for q in ds.questions:
        assert sorted(r.retrieve(q.question, TENANT, q.target_label).ids(q.target_label)) == q.gold


def test_router_and_tenant_isolation_on_aura(aura):
    g, ds = aura
    from graphrag_platform.embeddings import HashingEmbedder as H

    q = ds.questions[0]
    router = RouterRetriever(g, H(g.settings.embed_dim), "healthcare")
    assert router.retrieve(q.question, TENANT, q.target_label).items
    assert not Text2CypherRetriever(g, "healthcare").retrieve(q.question, "other-tenant", q.target_label).items
