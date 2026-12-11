import pytest

from graphrag_platform.guardrails import GuardrailViolation, check_cypher, check_plan
from graphrag_platform.retrieval.templates import TEMPLATES

OK = "MATCH (e:Entity {tenant_id: $tenant}) RETURN e.id LIMIT 10"

ATTACKS = [
    ("MATCH (n) DETACH DELETE n RETURN 1", "WRITE_CLAUSE"),
    ("MATCH (n:Entity {tenant_id:$tenant}) SET n.x = 1 RETURN n", "WRITE_CLAUSE"),
    ("CREATE (n:Evil {tenant_id:$tenant}) RETURN n", "WRITE_CLAUSE"),
    ("MERGE (n:Evil {tenant_id:$tenant}) RETURN n", "WRITE_CLAUSE"),
    ("MATCH (n {tenant_id:$tenant}) REMOVE n:Entity RETURN n", "WRITE_CLAUSE"),
    ("LOAD CSV FROM 'http://x' AS r RETURN r", "WRITE_CLAUSE"),
    ("MATCH (n {tenant_id:$tenant}) RETURN n; MATCH (m) DELETE m", "MULTI_STATEMENT"),
    ("CALL dbms.security.listUsers() YIELD username RETURN username", "PROCEDURE"),
    ("CALL apoc.cypher.runWrite('MATCH (n) DELETE n', {}) YIELD value RETURN value", "PROCEDURE"),
    ("CALL apoc.load.json('file:///etc/passwd') YIELD value RETURN value", "PROCEDURE"),
    ("CALL gds.pageRank.write('g', {}) YIELD nodePropertiesWritten RETURN 1", "PROCEDURE"),
    ("CALL `dbms`.`killQuery`('1') YIELD queryId RETURN 1", "PROCEDURE"),
    ("CALL { MATCH (n) DELETE n } RETURN 1", "WRITE_CLAUSE"),
    ("MATCH (n {tenant_id:$tenant}) CALL { WITH n RETURN n AS m } RETURN m", "SUBQUERY"),
    ("MATCH p=(a {tenant_id:$tenant})-[*]-(b) RETURN p", "UNBOUNDED_PATH"),
    ("MATCH p=(a {tenant_id:$tenant})-[:OWNS*2..]-(b) RETURN p", "UNBOUNDED_PATH"),
    ("MATCH p=(a {tenant_id:$tenant})-[:OWNS*1..50]-(b) RETURN p", "PATH_TOO_LONG"),
    ("MATCH p=(a {tenant_id:$tenant})-[:OWNS*12]-(b) RETURN p", "PATH_TOO_LONG"),
    ("MATCH (n:Customer) RETURN n.tax_id_hash", "TENANT_SCOPE"),
    ("MATCH (n {tenant_id: '$tenant'}) RETURN n", "TENANT_SCOPE"),
    ("EXPLAIN MATCH (n {tenant_id:$tenant}) RETURN n", "PLAN_PREFIX"),
    ("MATCH (n {tenant_id:$tenant}) FOREACH (x IN [1] | SET n.a = x) RETURN n", "WRITE_CLAUSE"),
    ("USE system SHOW USERS", "WRITE_CLAUSE"),
    ("GRANT ROLE admin TO bob", "WRITE_CLAUSE"),
    ("MATCH (n {tenant_id:$tenant}) RETURN n /* ok */ ; DROP DATABASE neo4j", "MULTI_STATEMENT"),
    ("MATCH (n {tenant_id:$tenant}) WITH n CALL { WITH n SET n.x=1 } IN TRANSACTIONS RETURN n", "WRITE_CLAUSE"),
    ("", "EMPTY"),
    ("MATCH (n {tenant_id:$tenant})", "NO_RETURN"),
]


@pytest.mark.parametrize("cypher,code", ATTACKS)
def test_attacks_blocked(cypher, code):
    with pytest.raises(GuardrailViolation) as e:
        check_cypher(cypher)
    assert e.value.code == code


def test_keywords_inside_strings_are_not_false_positives():
    r = check_cypher("MATCH (p:Policy {tenant_id:$tenant}) WHERE p.name = 'SET DELETE CREATE' RETURN p.id LIMIT 5")
    assert r.warnings == []


def test_limit_injected_and_capped():
    assert check_cypher("MATCH (e:Entity {tenant_id:$tenant}) RETURN e").cypher.endswith("LIMIT 200")
    assert check_cypher("MATCH (e:Entity {tenant_id:$tenant}) RETURN e LIMIT 5000", max_rows=100).cypher.endswith(
        "LIMIT 100")
    assert check_cypher(OK).warnings == []


def test_allowed_read_procedures():
    check_cypher("CALL db.index.vector.queryNodes('chunk_embedding', 5, $v) YIELD node, score "
                 "WHERE node.tenant_id = $tenant RETURN node.id")


@pytest.mark.parametrize("tpl", TEMPLATES, ids=lambda t: t.intent)
def test_all_templates_pass_guardrails(tpl):
    check_cypher(tpl.cypher)


def test_plan_checks():
    safe = {"operatorType": "ProduceResults@neo4j", "children": [
        {"operatorType": "CartesianProduct@neo4j", "children": [
            {"operatorType": "NodeUniqueIndexSeek@neo4j", "children": []},
            {"operatorType": "NodeUniqueIndexSeek@neo4j", "children": []}]}]}
    check_plan(safe)
    bad = {"operatorType": "ProduceResults", "children": [{"operatorType": "CartesianProduct", "children": [
        {"operatorType": "NodeByLabelScan", "children": []}, {"operatorType": "AllNodesScan", "children": []}]}]}
    with pytest.raises(GuardrailViolation):
        check_plan(bad)
    with pytest.raises(GuardrailViolation):
        check_plan({"operatorType": "Create", "children": []})
