# Product feature gap analysis

Gaps encountered while building this platform, mapped to the customer need. Each gap lists the
workaround implemented here. Verify against the current Neo4j release before raising.

| Gap | Customer need | Workaround in this repo | Suggested product capability |
|---|---|---|---|
| Text2Cypher safety is left to each application | Safe natural-language querying for regulated users | `guardrails.py`: static + EXPLAIN checks, read-only role | Server-side "safe query" mode: deny writes/procedures, require parameters, path and row limits per role |
| Entity linking is not a first-class retrieval step | Reliable anchors for GraphRAG | Exact n-gram index lookup + full-text + verification | Built-in entity-linking procedure combining range, full-text and vector indexes |
| Vector index filtering by tenant happens after top-k | Multi-tenant vector search without over-fetching | Over-fetch ×20 then filter | Pre-filtered vector search on indexed properties (tenant, label) |
| Evaluation of GraphRAG answers | Proving value in PoCs | `eval/` harness with ground truth, judge calibration | GraphRAG evaluation toolkit in neo4j-graphrag (ground-truth sets, judge κ) |
| Reproducible benchmark datasets | Comparable PoCs across customers | Synthetic generators with injected ground truth | Published reference datasets with gold question sets |
| Provenance conventions | Explainable, auditable answers | `EntityBase` contract, `pipeline_run_id`, MENTIONS spans | Documented provenance model and lineage helpers in the KG builder |
| Ontology to schema round-trip | Governance teams use OWL/SHACL | Python ontology → OWL/SHACL + constraints | Tighter n10s/SHACL ↔ constraint generation |
