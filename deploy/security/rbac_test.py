"""Apply cypher/security/rbac_enterprise.cypher to a real Neo4j Enterprise server and test each role.

Expects a seeded database and admin credentials in NEO4J_URI / NEO4J_PASSWORD.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from neo4j import GraphDatabase
from neo4j.exceptions import Neo4jError

from graphrag_platform.config import get_settings
from graphrag_platform.datagen import generate_finance, generate_healthcare
from graphrag_platform.db import Graph
from graphrag_platform.embeddings import get_embedder
from graphrag_platform.ingestion.writer import write_dataset
from graphrag_platform.migrate import split_statements
from graphrag_platform.retrieval import GraphExpandRetriever, Text2CypherRetriever, VectorRetriever

sys.path.insert(0, str(Path(__file__).parents[1] / "resilience"))
from report import Report  # noqa: E402

ROOT = Path(__file__).parents[2]
PASSWORD = "role-test-password-1"
ROLES = ["graphrag_viewer", "graphrag_text2cypher", "graphrag_investigator", "graphrag_ingest"]
RESTRICTED = [("Provider", "license_number"), ("Customer", "tax_id_hash"), ("Customer", "date_of_birth"),
              ("Account", "iban_hash")]


def user(role: str) -> str:
    return role.replace("graphrag_", "svc_")


def graph_for(role: str) -> Graph:
    s = get_settings()
    return Graph(s, driver=GraphDatabase.driver(s.neo4j_uri, auth=(user(role), PASSWORD)))


def refused(driver, cypher: str, database: str = "neo4j") -> tuple[bool, str]:
    """True when the server rejects the statement for lack of privilege."""
    try:
        driver.execute_query(cypher, database_=database)
    except Neo4jError as e:
        return "Forbidden" in (e.code or ""), e.code
    return False, "statement was allowed"


def count(g: Graph, label: str, prop: str) -> int:
    return g.read(f"MATCH (n:{label}) WHERE n.{prop} IS NOT NULL RETURN count(n) AS c")[0]["c"]


def main() -> int:
    s = get_settings()
    rep = Report("rbac", "Neo4j Enterprise database-level RBAC",
                 "Roles from cypher/security/rbac_enterprise.cypher on one Neo4j 5 Enterprise container, "
                 "tested by logging in as a separate database user per role.")
    admin = GraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
    graphs: dict[str, Graph] = {}
    try:
        script = (ROOT / "cypher" / "security" / "rbac_enterprise.cypher").read_text(encoding="utf-8")
        statements = split_statements(script)
        for stmt in statements:
            admin.execute_query(stmt, database_="system")
        rep.check("role script applies", True, f"{len(statements)} statements")
        for role in ROLES:
            admin.execute_query(f"CREATE USER {user(role)} IF NOT EXISTS SET PASSWORD '{PASSWORD}' "
                                "CHANGE NOT REQUIRED", database_="system")
            admin.execute_query(f"GRANT ROLE {role} TO {user(role)}", database_="system")
            graphs[role] = graph_for(role)

        owner = Graph(s, driver=admin)
        for label, prop in RESTRICTED:
            total = count(owner, label, prop)
            for role in ("graphrag_viewer", "graphrag_text2cypher"):
                seen = count(graphs[role], label, prop)
                rep.check(f"{user(role)} cannot read {label}.{prop}", total > 0 and seen == 0,
                          f"admin sees {total}, role sees {seen}")
        inv = count(graphs["graphrag_investigator"], "Customer", "tax_id_hash")
        rep.check("svc_investigator reads restricted properties", inv > 0, f"{inv} visible")
        value = owner.read("MATCH (c:Customer) RETURN c.tax_id_hash AS v LIMIT 1")[0]["v"]
        hits = graphs["graphrag_viewer"].read(
            "MATCH (c:Customer) WHERE c.tax_id_hash = $v RETURN count(c) AS c", v=value)[0]["c"]
        rep.check("restricted value cannot be probed with a filter", hits == 0, f"{hits} rows matched")

        attempts = {
            "create a node": "CREATE (:Intruder)",
            "change a property": "MATCH (n:Entity) WITH n LIMIT 1 SET n.name = 'x'",
            "delete data": "MATCH (n:Entity) WITH n LIMIT 1 DETACH DELETE n",
            "create an index": "CREATE INDEX intruder IF NOT EXISTS FOR (n:Entity) ON (n.intruder)",
        }
        for role in ("graphrag_viewer", "graphrag_text2cypher", "graphrag_investigator"):
            for what, cypher in attempts.items():
                ok, code = refused(graphs[role].driver, cypher)
                rep.check(f"{user(role)} may not {what}", ok, code)
        for role in ROLES:
            ok, code = refused(graphs[role].driver, "CREATE USER intruder SET PASSWORD 'intruder-pass-1'", "system")
            rep.check(f"{user(role)} may not create users", ok, code)
        for proc in ("apoc.meta.schema()", "dbms.listConfig()"):
            ok, code = refused(graphs["graphrag_text2cypher"].driver, f"CALL {proc}")
            rep.check(f"svc_text2cypher may not call {proc}", ok, code)

        embedder = get_embedder(s.embed_provider, s.embed_dim)
        for role in ("graphrag_viewer", "graphrag_text2cypher"):
            exact = total = 0
            for ds in (generate_healthcare(), generate_finance()):
                t2c = Text2CypherRetriever(graphs[role], ds.domain)
                for q in ds.questions:
                    total += 1
                    exact += sorted(t2c.retrieve(q.question, ds.tenant_id, q.target_label).ids(q.target_label)) == q.gold
                q = ds.questions[0]
                expand = GraphExpandRetriever(graphs[role], embedder, ds.domain)
                assert expand.retrieve(q.question, ds.tenant_id, q.target_label).items
                assert VectorRetriever(graphs[role], embedder).retrieve(q.question, ds.tenant_id).chunks
            rep.check(f"retrieval works as {user(role)}", exact == total,
                      f"{exact}/{total} template questions exact; graph expansion and vector search return results")

        small = generate_finance(scale=0.1, tenant_id="rbac-ingest")
        write_dataset(graphs["graphrag_ingest"], small, embedder)
        n = owner.read("MATCH (n:Entity {tenant_id: 'rbac-ingest'}) RETURN count(n) AS c")[0]["c"]
        rep.check("svc_ingest can load a dataset", n == len(small.entities), f"{n} of {len(small.entities)} entities")

        os.environ |= {"NEO4J_USERNAME": "svc_viewer", "NEO4J_PASSWORD": PASSWORD, "AUTH_DISABLED": "true"}
        from fastapi.testclient import TestClient

        from graphrag_platform.api import main as api

        r = TestClient(api.app).post("/v1/query", json={
            "domain": "finance", "question": "Which policies govern the Current Account product?"})
        rep.check("API answers when connected as the read-only account",
                  r.status_code == 200 and bool(r.json()["claims"]), f"HTTP {r.status_code}")

        admin.execute_query("ALTER USER svc_viewer SET STATUS SUSPENDED", database_="system")
        blocked = GraphDatabase.driver(s.neo4j_uri, auth=("svc_viewer", PASSWORD))
        try:
            blocked.verify_connectivity()
            rep.check("suspended account cannot connect", False, "connected")
        except Exception as e:
            rep.check("suspended account cannot connect", True, type(e).__name__)
        finally:
            blocked.close()
    except Exception as e:
        rep.check("test run completed", False, f"{type(e).__name__}: {e}"[:300])
    finally:
        rep.write("results/security-enterprise")
        for g in graphs.values():
            g.close()
        admin.close()
    return 0 if rep.passed else 1


if __name__ == "__main__":
    sys.exit(main())
