"""Curated, parameterised Cypher templates (the intent catalogue).

Production Text2Cypher deployments usually combine a reviewed template catalogue for
high-value questions with LLM generation for the long tail. Templates are also used as
few-shot examples for the LLM path. Every template returns id, name, label, evidence.
"""

from __future__ import annotations

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class Template:
    intent: str
    domain: str
    pattern: re.Pattern
    params: dict[str, str]  # parameter name -> entity label to link
    target_label: str
    cypher: str
    example: str


def _t(intent, domain, pattern, params, target, cypher, example):
    return Template(intent, domain, re.compile(pattern, re.IGNORECASE), params, target, cypher.strip(), example)


TEMPLATES: list[Template] = [
    _t("study_org", "healthcare", r"\bwhich organi[sz]ation conducts\b", {"study": "ResearchStudy"},
       "Organization", """
MATCH (s:Entity {tenant_id: $tenant, id: $study})<-[:CONDUCTS]-(o:Organization)
RETURN o.id AS id, o.name AS name, 'Organization' AS label, [s.id] AS evidence
""", "Which organization conducts Study X?"),
    _t("pair_studies", "healthcare", r"\bstudies connect\b",
       {"medication": "Medication", "condition": "Condition"}, "ResearchStudy", """
MATCH (m:Entity {tenant_id: $tenant, id: $medication})<-[:INVESTIGATES]-(s:ResearchStudy)
      -[:INVESTIGATES]->(c:Entity {tenant_id: $tenant, id: $condition})
RETURN DISTINCT s.id AS id, s.name AS name, 'ResearchStudy' AS label, [m.id, c.id] AS evidence
""", "Which research studies connect Medication X to Condition Y?"),
    _t("med_orgs", "healthcare", r"\borgani[sz]ations (are )?conduct(ing)? (related )?research on\b",
       {"medication": "Medication"}, "Organization", """
MATCH (m:Entity {tenant_id: $tenant, id: $medication})<-[:INVESTIGATES]-(s:ResearchStudy)
      <-[:CONDUCTS]-(o:Organization)
RETURN o.id AS id, o.name AS name, 'Organization' AS label, collect(DISTINCT s.id)[..10] AS evidence
""", "Which organizations are conducting research on Medication X?"),
    _t("conflicts", "healthcare", r"\bconflicting evidence\b",
       {"medication": "Medication", "condition": "Condition"}, "ResearchStudy", """
MATCH (m:Entity {tenant_id: $tenant, id: $medication})<-[:INVESTIGATES]-(s:ResearchStudy)
      -[:INVESTIGATES]->(c:Entity {tenant_id: $tenant, id: $condition})
MATCH (s)-[:REPORTS]->(f:Finding)
WHERE f.direction IN ['positive', 'negative']
WITH m, c, collect({id: s.id, name: s.name, direction: f.direction, finding: f.id}) AS rows
WHERE any(r IN rows WHERE r.direction = 'positive') AND any(r IN rows WHERE r.direction = 'negative')
UNWIND rows AS r
RETURN r.id AS id, r.name AS name, 'ResearchStudy' AS label, [r.finding, r.direction] AS evidence
""", "What conflicting evidence exists for Medication X in Condition Y?"),
    _t("guideline_policies", "healthcare", r"\bpolicies reference the same research evidence\b",
       {"guideline": "ClinicalGuideline"}, "Policy", """
MATCH (g:Entity {tenant_id: $tenant, id: $guideline})-[:REFERENCES]->(d:ResearchDocument)
      <-[:REFERENCES]-(p:Policy)
RETURN p.id AS id, p.name AS name, 'Policy' AS label, collect(DISTINCT d.id) AS evidence
""", "Which institutional policies reference the same research evidence as Guideline X?"),
    _t("flagged_neighbourhood", "finance", r"\baccounts have (direct or )?indirect relationships\b",
       {"transaction": "Transaction"}, "Account", """
MATCH (t:Entity {tenant_id: $tenant, id: $transaction})-[:SENT|RECEIVED_BY]-(a:Account)
WITH collect(DISTINCT a) AS direct
UNWIND direct AS a
OPTIONAL MATCH (a)-[:SENT|RECEIVED_BY]-(:Transaction)-[:SENT|RECEIVED_BY]-(b:Account)
WITH direct, collect(DISTINCT b) AS indirect
UNWIND direct + indirect AS x
WITH DISTINCT x, x IN direct AS is_direct
RETURN x.id AS id, x.name AS name, 'Account' AS label,
       [CASE WHEN is_direct THEN 'direct' ELSE 'indirect' END] AS evidence
""", "Which accounts have direct or indirect relationships with flagged Transaction X?"),
    _t("shared_counterparties", "finance", r"\bshare common counterparties\b",
       {"organization": "Organization"}, "Organization", """
MATCH (o:Entity {tenant_id: $tenant, id: $organization})-[:TRANSACTS_WITH]->(cp:Counterparty)
      <-[:TRANSACTS_WITH]-(x:Organization)
WHERE x <> o
RETURN x.id AS id, x.name AS name, 'Organization' AS label, collect(DISTINCT cp.id)[..10] AS evidence
""", "Which organizations share common counterparties with Org X?"),
    _t("ownership_customers", "finance", r"\bcustomers are connected\b.*\bownership\b",
       {"organization": "Organization"}, "Customer", """
MATCH p = (o:Entity {tenant_id: $tenant, id: $organization})<-[:OWNS*1..6]-(c:Customer)
WITH c, p ORDER BY length(p)
WITH c, collect(p)[0] AS shortest
RETURN c.id AS id, c.name AS name, 'Customer' AS label, [n IN nodes(shortest) | n.id] AS evidence
""", "Which customers are connected to Org X through multiple levels of ownership?"),
    _t("product_policies", "finance", r"\bpolicies govern\b", {"product": "Product"}, "Policy", """
MATCH (p:Entity {tenant_id: $tenant, id: $product})<-[:GOVERNS]-(pol:Policy)
RETURN pol.id AS id, pol.name AS name, 'Policy' AS label, [p.id] AS evidence
""", "Which policies govern the X product?"),
    _t("alert_evidence", "finance", r"\bevidence supports\b", {"alert": "RiskAlert"}, "EvidenceDocument", """
MATCH (a:Entity {tenant_id: $tenant, id: $alert})<-[:SUPPORTS]-(e:EvidenceDocument)
RETURN e.id AS id, e.name AS name, 'EvidenceDocument' AS label, [a.id] AS evidence
""", "What evidence supports Risk Alert X?"),
]


def match_template(question: str, domain: str) -> Template | None:
    for t in TEMPLATES:
        if t.domain == domain and t.pattern.search(question):
            return t
    return None


def bind_params(template: Template, linked: list[dict]) -> dict[str, str] | None:
    params: dict[str, str] = {}
    for pname, label in template.params.items():
        cands = [e for e in linked if e["label"] == label and e["id"] not in params.values()]
        if not cands:
            return None
        params[pname] = cands[0]["id"]
    return params
