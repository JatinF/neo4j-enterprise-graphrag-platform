# Roadmap recommendations

Prioritised by customer impact × frequency observed in delivery (see field observations F1-F7).

| Priority | Recommendation | Why now | Success signal |
|---|---|---|---|
| P0 | **Safe query mode for generated Cypher** (role-scoped deny lists, mandatory parameters, plan limits) | Every regulated GraphRAG deployment rebuilds this; security reviews block go-live without it | Fewer custom guardrail layers; faster security sign-off |
| P0 | **Pre-filtered vector search** (tenant/label filters inside the index query) | Multi-tenant SaaS and RBAC-filtered retrieval need complete top-k without over-fetch | Recall at k unchanged with filters; lower latency |
| P1 | **Entity-linking retriever** in neo4j-graphrag combining exact, full-text and vector candidates | Linking errors are the most common root cause of wrong multi-hop answers | Higher Text2Cypher accuracy on unseen phrasing |
| P1 | **GraphRAG evaluation kit** (gold-set builders, deterministic metrics, judge calibration) | Customers ask "prove it" in every PoC | Shorter PoCs with agreed metrics |
| P2 | **Reference datasets and question sets** per industry (synthetic, with ground truth) | Comparable demos and training without customer data | Reuse across field teams |
| P2 | **Provenance and lineage helpers** in the KG builder (`pipeline_run_id`, source spans, rollback) | Auditability and safe re-ingest | Fewer bespoke lineage implementations |
| P3 | **Ontology round-trip tooling** (OWL/SHACL ↔ constraints ↔ extraction schema) | Governance-led customers | Ontology changes ship as migrations automatically |

Feedback loop: each recommendation links to a field observation and a measurable artefact in this
repository, so product teams can reproduce the evidence.
