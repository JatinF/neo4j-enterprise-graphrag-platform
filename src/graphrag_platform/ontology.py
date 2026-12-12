"""Canonical ontology for both domains.

This module is the single source of truth. `scripts/export_owl.py` generates the
OWL/Turtle files under ontology/, and the same definitions drive:
  * the label / relationship allow-list used by the graph writer,
  * the schema text injected into Text2Cypher prompts,
  * RBAC (which labels and properties a role may read).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class RelType:
    name: str
    source: str
    target: str
    description: str


@dataclass(frozen=True)
class Domain:
    name: str
    prefix: str
    classes: dict[str, str]
    relationships: tuple[RelType, ...]
    restricted_properties: dict[str, tuple[str, ...]]
    properties: dict[str, str]  # readable class-specific properties, shown to Text2Cypher


HEALTHCARE = Domain(
    name="healthcare",
    prefix="hc",
    classes={
        "Condition": "A medical condition (synthetic).",
        "Symptom": "A symptom associated with a condition.",
        "Medication": "A synthetic medication or compound.",
        "ResearchStudy": "A research study investigating medications and conditions.",
        "Finding": "A reported study outcome with a direction (positive|negative|null).",
        "ResearchDocument": "A document that supports or contradicts findings.",
        "Provider": "A healthcare provider.",
        "Organization": "An institution conducting research.",
        "ClinicalGuideline": "A guideline that references research evidence.",
        "Policy": "An institutional policy.",
    },
    relationships=(
        RelType("HAS_SYMPTOM", "Condition", "Symptom", "Condition is associated with a symptom."),
        RelType("INVESTIGATED_FOR", "Medication", "Condition", "Medication investigated for a condition."),
        RelType("INVESTIGATES", "ResearchStudy", "Medication|Condition", "Study investigates an entity."),
        RelType("REPORTS", "ResearchStudy", "Finding", "Study reports a finding."),
        RelType("ABOUT", "Finding", "Medication|Condition", "Finding concerns an entity."),
        RelType("SUPPORTS", "ResearchDocument", "Finding", "Document supports a finding."),
        RelType("CONDUCTS", "Organization", "ResearchStudy", "Organization conducts a study."),
        RelType("AFFILIATED_WITH", "Provider", "Organization", "Provider affiliation."),
        RelType("REFERENCES", "ClinicalGuideline|Policy", "ResearchDocument", "References evidence."),
        RelType("GOVERNS", "Policy", "Organization", "Policy governs an organization's processes."),
    ),
    restricted_properties={"Provider": ("license_number",)},
    properties={"ResearchStudy": "phase (string), year (integer)",
                "Finding": "direction ('positive'|'negative'|'null'), effect_size (float)"},
)

FINANCE = Domain(
    name="finance",
    prefix="fin",
    classes={
        "Customer": "A (synthetic) bank customer.",
        "Account": "A bank account.",
        "Transaction": "A funds transfer between accounts.",
        "Counterparty": "An external counterparty on a transaction.",
        "Organization": "A legal entity that can own other entities.",
        "Product": "A financial product.",
        "RiskIndicator": "A risk signal attached to transactions.",
        "RiskAlert": "An alert raised against an account or customer.",
        "Policy": "An internal policy governing products.",
        "Regulation": "An external regulation defining requirements.",
        "Requirement": "A compliance requirement.",
        "EvidenceDocument": "A document supporting a risk assessment.",
    },
    relationships=(
        RelType("OWNS", "Customer|Organization", "Account|Organization", "Ownership (pct property)."),
        RelType("SENT", "Account", "Transaction", "Account sent a transaction."),
        RelType("RECEIVED_BY", "Transaction", "Account", "Transaction received by an account."),
        RelType("WITH_COUNTERPARTY", "Transaction", "Counterparty", "Transaction counterparty."),
        RelType("TRANSACTS_WITH", "Organization", "Counterparty", "Organization trades with counterparty."),
        RelType("FLAGGED_BY", "Transaction", "RiskIndicator", "Transaction raised a risk indicator."),
        RelType("CONCERNS", "RiskAlert", "Account|Customer", "Alert subject."),
        RelType("SUPPORTS", "EvidenceDocument", "RiskAlert", "Evidence for an alert."),
        RelType("OF_PRODUCT", "Account", "Product", "Account is of a product type."),
        RelType("GOVERNS", "Policy", "Product", "Policy governs a product."),
        RelType("IMPLEMENTS", "Policy", "Requirement", "Policy implements a requirement."),
        RelType("DEFINES", "Regulation", "Requirement", "Regulation defines a requirement."),
    ),
    restricted_properties={"Customer": ("tax_id_hash", "date_of_birth"), "Account": ("iban_hash",)},
    properties={"Customer": "segment ('retail'|'sme'|'private')",
                "Transaction": "amount (float), timestamp (ISO-8601 string)",
                "RiskIndicator": "type (string)"},
)

DOMAINS = {d.name: d for d in (HEALTHCARE, FINANCE)}

LEXICAL_LABELS = {"Document", "Chunk", "Assertion", "Community", "PipelineRun", "Entity"}
LEXICAL_RELS = {"PART_OF", "NEXT", "MENTIONS", "SUBJECT_OF", "OBJECT", "IN_COMMUNITY", "HAS_CHUNK"}


def all_labels() -> set[str]:
    out = set(LEXICAL_LABELS)
    for d in DOMAINS.values():
        out |= set(d.classes)
    return out


def all_rel_types() -> set[str]:
    out = set(LEXICAL_RELS)
    for d in DOMAINS.values():
        out |= {r.name for r in d.relationships}
    return out


def schema_text(domain: str, hide_properties: bool = True) -> str:
    """Compact schema description for Text2Cypher prompts."""
    d = DOMAINS[domain]
    lines = [f"Domain: {d.name}. Every node has :Entity plus its class label, and properties "
             "id, tenant_id, name, canonical_name. Always filter by tenant_id = $tenant."]
    lines.append("Node labels: " + ", ".join(sorted(d.classes)))
    lines.append("Relationships:")
    for r in d.relationships:
        lines.append(f"  (:{r.source})-[:{r.name}]->(:{r.target})  // {r.description}")
    lines.append("Class properties:")
    lines += [f"  {label}: {props}" for label, props in d.properties.items()]
    if not hide_properties:
        for label, props in d.restricted_properties.items():
            lines.append(f"Restricted on {label}: {', '.join(props)}")
    return "\n".join(lines)
