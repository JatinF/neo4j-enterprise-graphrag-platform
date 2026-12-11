# Customer implementation playbook: GraphRAG on Neo4j

## 1. Discovery (week 0)
- Which decisions will the answers support, and who acts on them (analyst, investigator, clinician-researcher)?
- Which questions fail today with search or vector RAG? Collect 30-50 real questions.
- Data inventory: structured systems of record, documents, APIs; update frequency; sensitivity classes.
- Non-functional: latency SLO, tenancy, residency, audit retention, LLM hosting constraints.

## 2. Qualification: is a graph the right tool?
Good fit: questions about **relationships** (multi-hop, ownership, lineage, dependency), **aggregation
across documents**, **conflicting evidence**, explainability requirements.
Poor fit: single-document lookup, pure semantic similarity, no stable entity identity in the data.
Recommendation if poor fit: hybrid vector + full-text RAG (R2 in this repo) and revisit.

## 3. Modelling workshop (week 1)
1. List entities and relationships from the question set, not from the source schemas.
2. Define identity and provenance for each entity (see `models.EntityBase`).
3. Choose the reified-assertion pattern only where evidence or conflict must be modelled.
4. Write the ontology (`ontology.py`), then generate OWL/SHACL, constraints and the Text2Cypher schema.

## 4. Six-week proof of concept
| Week | Deliverable | Exit criterion |
|---|---|---|
| 1 | Schema migrations, ingestion of 1-2 structured sources | Idempotent load, constraints online |
| 2 | Documents → lexical graph, entity linking/resolution | ER F1 measured on a labelled sample |
| 3 | Retrievers R1-R4, guardrails | Red-team suite 100 % blocked |
| 4 | Benchmark on the customer question set | Agreed metrics vs baseline |
| 5 | API, RBAC mapped to customer IdP, audit | Security review passed |
| 6 | Demo, sizing, production plan | Go / no-go |

## 5. Success criteria (agree up front)
- Answer F1 / recall on multi-hop questions vs the current baseline (target set per use case).
- Groundedness: 100 % of claims carry a citation or graph evidence path.
- p95 latency within SLO; zero tenant leakage in RBAC tests.

## 6. Production readiness checklist
- [ ] Enterprise/Aura edition decision (NODE KEY, property RBAC, clustering, backups)
- [ ] Migrations in CI; PROFILE regression thresholds for top queries
- [ ] Read-only database user for generated Cypher; transaction timeouts
- [ ] PII redaction before external LLM calls, or local models for restricted tenants
- [ ] Audit log shipped to SIEM; retention configured
- [ ] Re-embedding plan (new vector index per model change, see ADR)
- [ ] Runbook: re-ingest, rollback a pipeline run (`pipeline_run_id`), index rebuild
