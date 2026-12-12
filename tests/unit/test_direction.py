from graphrag_platform.retrieval.direction import fix_directions
from graphrag_platform.retrieval.graph import Text2CypherRetriever


def test_reversed_arrow_is_flipped():
    q = "MATCH (m:Medication)<-[:INVESTIGATES]-(s:ResearchStudy)-[:CONDUCTS]->(o:Organization) RETURN o"
    assert "(s:ResearchStudy)<-[:CONDUCTS]-(o:Organization)" in fix_directions(q, "healthcare")


def test_correct_query_is_unchanged():
    q = "MATCH (o:Organization)-[:CONDUCTS]->(s:ResearchStudy {tenant_id: $tenant}) RETURN s"
    assert fix_directions(q, "healthcare") == q


def test_variable_length_uses_known_entity_ids():
    q = "MATCH (o:Entity {tenant_id: $tenant, id: 'fin-org-1'})-[:OWNS*2..5]->(c:Customer) RETURN c"
    assert "<-[:OWNS*2..5]-(c:Customer)" in fix_directions(q, "finance", {"fin-org-1": "Organization"})


def test_unknown_labels_and_undirected_are_left_alone():
    for q in ("MATCH (a)-[:CONDUCTS]->(b) RETURN b", "MATCH (s:ResearchStudy)-[:CONDUCTS]-(o:Organization) RETURN o"):
        assert fix_directions(q, "healthcare") == q


def test_prompt_examples_use_no_undeclared_parameters():
    import re

    for domain in ("healthcare", "finance"):
        prompt = Text2CypherRetriever(graph=None, domain=domain).build_prompt("q", [])
        assert set(re.findall(r"\$\w+", prompt)) == {"$tenant"}
