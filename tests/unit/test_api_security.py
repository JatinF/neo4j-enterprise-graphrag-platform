import pytest
from fastapi.testclient import TestClient

from graphrag_platform.api import main
from graphrag_platform.security import TENANTS, AuditLog, Principal, issue_token, redact, verify_token

SECRET = "test-secret"


class FakeGraph:
    def __init__(self):
        self.calls = []

    def read(self, cypher, timeout=None, **params):
        self.calls.append((cypher, params))
        if "entity_names" in cypher:
            return [{"id": "fin-prod-0", "name": "Current Account", "canonical_name": "current account",
                     "label": "Product", "score": 3.0}]
        if "GOVERNS" in cypher:
            return [{"id": "fin-pol-01", "name": "Policy Zed", "label": "Policy", "evidence": ["fin-prod-0"]}]
        if "MENTIONS" in cypher and "PART_OF" in cypher:
            return [{"entity_id": "fin-pol-01", "cites": [{"chunk_id": "c#0", "document_id": "d",
                                                          "title": "t", "uri": "u", "snippet": "s"}]}]
        if "properties(e)" in cypher:
            return [{"entity": {"id": "fin-cust-1", "name": "C", "tax_id_hash": "SECRET", "embedding": [0.1]},
                     "neighbours": []}]
        if "nodes" in cypher and "rels" in cypher:
            return [{"nodes": [{"id": "fin-pol-01"}], "rels": [None]}]
        return []

    def verify(self):
        return None


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("JWT_SECRET", SECRET)
    monkeypatch.setenv("AUDIT_LOG_PATH", str(tmp_path / "audit.jsonl"))
    for f in (main.settings, main.graph, main.audit, main.llm, main.embedder):
        f.cache_clear()
    fake = FakeGraph()
    monkeypatch.setattr(main, "graph", lambda: fake)
    return TestClient(main.app)


def tok(role):
    return {"Authorization": "Bearer " + issue_token(SECRET, f"{role}-user", role, list(TENANTS.values()))}


def test_health(client):
    assert client.get("/healthz").json() == {"status": "ok"}
    assert client.get("/readyz").json() == {"status": "ready"}


def test_auth_required(client):
    assert client.post("/v1/query", json={"domain": "finance", "question": "x y z"}).status_code == 401
    bad = {"Authorization": "Bearer " + issue_token("other", "u", "admin", ["finance-demo"])}
    assert client.post("/v1/query", json={"domain": "finance", "question": "x y z"}, headers=bad).status_code == 401


def test_query_text2cypher_with_citations_and_audit(client):
    r = client.post("/v1/query", headers=tok("analyst"),
                    json={"domain": "finance", "question": "Which policies govern the Current Account product?"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["intent"] == "product_policies"
    assert body["claims"][0]["entity_id"] == "fin-pol-01" and body["claims"][0]["citation_ids"] == ["c1"]
    assert body["groundedness"] == 1.0 and body["cypher"]
    log = client.get("/v1/admin/audit", headers=tok("auditor")).json()
    assert log[-1]["action"] == "query" and log[-1]["subject"] == "analyst-user"


def test_rbac(client):
    assert client.post("/v1/query", headers=tok("investigator"),
                       json={"domain": "healthcare", "question": "abc def"}).status_code == 403
    assert client.post("/v1/query", headers=tok("viewer"),
                       json={"domain": "finance", "question": "abc def", "strategy": "text2cypher"}).status_code == 403
    assert client.get("/v1/admin/audit", headers=tok("analyst")).status_code == 403
    assert client.post("/v1/cypher/generate", headers=tok("viewer"),
                       json={"domain": "finance", "question": "abc def"}).status_code == 403


def test_restricted_properties_redacted_by_role(client):
    v = client.get("/v1/entities/finance/fin-cust-1", headers=tok("viewer")).json()
    assert "tax_id_hash" not in v["entity"] and "embedding" not in v["entity"]
    i = client.get("/v1/entities/finance/fin-cust-1", headers=tok("investigator")).json()
    assert i["entity"]["tax_id_hash"] == "SECRET" and "embedding" not in i["entity"]


def test_cypher_validate_and_generate(client):
    bad = client.post("/v1/cypher/validate", headers=tok("analyst"), json={"cypher": "MATCH (n) DETACH DELETE n"})
    assert bad.json()["allowed"] is False and bad.json()["code"] == "WRITE_CLAUSE"
    g = client.post("/v1/cypher/generate", headers=tok("analyst"),
                    json={"domain": "finance", "question": "Which policies govern the Current Account product?"})
    assert g.json()["source"] == "template" and g.json()["params"] == {"product": "fin-prod-0"}


def test_ontology_and_metrics(client):
    o = client.get("/v1/ontology/healthcare", headers=tok("viewer")).json()
    assert "Medication" in o["classes"]
    assert client.get("/v1/ontology/nope", headers=tok("viewer")).status_code == 404
    assert "graphrag_requests_total" in client.get("/metrics").text


def test_token_roundtrip_and_redact(tmp_path):
    p = verify_token(SECRET, issue_token(SECRET, "a", "viewer", ["finance-demo"]))
    assert p.role == "viewer" and p.can_domain("finance") and not p.can_domain("healthcare")
    data = {"rows": [{"license_number": "L", "name": "x", "embedding": [1]}]}
    assert redact(data, Principal("a", "viewer", ()), "healthcare") == {"rows": [{"name": "x"}]}
    log = AuditLog(str(tmp_path / "a.jsonl"))
    log.record(p, "x", detail=1)
    assert log.tail()[0]["detail"] == 1
