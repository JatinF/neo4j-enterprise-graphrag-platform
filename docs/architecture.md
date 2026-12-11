# Architecture

```
React + Cytoscape.js UI ──REST──▶ FastAPI (JWT · RBAC · audit · /metrics)
                                     │
            ┌────────────────────────┼─────────────────────────┐
            ▼                        ▼                         ▼
   Ingestion pipeline        Retrieval layer              Explainability
   datagen / connectors      R1 vector  R2 hybrid(RRF)    citations per claim
   chunk → embed → write     R3 graph expansion           evidence subgraph
   entity resolution         R4 Text2Cypher (guarded)     generated Cypher
   GDS enrichment            R5 community (global)
                             R6 router / LangGraph agent
            └────────────────────────┼─────────────────────────┘
                                     ▼
                Neo4j 5 (Community / Enterprise / AuraDB)
       constraints · range + full-text + vector indexes · APOC · GDS
```

## One canonical graph, two layers

* **Domain graph**: every node carries `:Entity` plus its ontology class (`:Entity:Medication`), with
  the identity/provenance contract in `models.EntityBase` (`tenant_id`, `id`, `canonical_name`,
  `source_ids`, `extraction_method`, `confidence`, `sensitivity`, `pipeline_run_id`, `version`, ...).
* **Lexical graph**: `(:Chunk)-[:PART_OF]->(:Document)`, `(:Chunk)-[:NEXT]->(:Chunk)`,
  `(:Chunk)-[:MENTIONS]->(:Entity)`. This is what links every graph answer back to source text.
* **Communities**: `(:Entity)-[:IN_COMMUNITY]->(:Community {summary, summary_embedding})` from GDS Leiden.

## Where each requirement lives

| Capability | Module |
|---|---|
| Driver, managed transactions, EXPLAIN/PROFILE | `src/graphrag_platform/db.py` |
| Versioned schema migrations | `cypher/migrations`, `migrate.py` |
| Ontology (OWL + SHACL generated) | `ontology.py`, `scripts/export_owl.py`, `ontology/` |
| Synthetic data with ground truth | `datagen/` |
| Batched, idempotent ingestion | `ingestion/writer.py` |
| LLM KG construction (neo4j-graphrag SimpleKGPipeline) | `ingestion/unstructured.py` |
| Entity resolution | `resolution.py` |
| Retrievers R1-R4, R6 | `retrieval/` |
| GDS (PageRank, Leiden) + R5 global search | `gds.py` |
| Text2Cypher guardrails | `guardrails.py` |
| LangChain / LlamaIndex adapters, LangGraph agent | `adapters.py` |
| Citations + evidence subgraph | `explain.py` |
| Benchmark + metrics | `eval/` |
| AuthN/Z, redaction, audit | `security.py`, `cypher/security/rbac_enterprise.cypher` |
| PROFILE case studies | `perf.py` |
| API / UI | `api/main.py`, `ui/` |
| Deploy | `docker-compose.yml`, `Dockerfile`, `deploy/helm` |
