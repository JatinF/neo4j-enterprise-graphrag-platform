# Reference architectures

## A. AuraDB + managed LLM (fastest path)
AuraDB Professional / Business Critical · API on a managed container service · hosted LLM.
Use `.env.aura.example` (`NEO4J_EDITION=aura`, `neo4j+s://`). APOC Core is available on Aura; GDS
runs as **Aura Graph Analytics** (serverless sessions) rather than in-database plugin procedures, so
`gds.py` projections run in a session.

## B. Self-managed Neo4j Enterprise on Kubernetes (regulated data)
`deploy/helm/graphrag` (official `neo4j/neo4j` chart as a dependency) · private LLM (Ollama or vLLM)
· NetworkPolicy restricting Bolt to the API · External Secrets · property-level RBAC from
`cypher/security/rbac_enterprise.cypher`. Choose database-per-tenant for hard isolation.

## C. Hybrid: lakehouse to graph via CDC
Systems of record → Kafka (Neo4j Connector for Kafka, CDC) → Neo4j; documents land in object storage
and flow through the ingestion pipeline. Graph analytics results (PageRank, communities) are written
back to the lakehouse for BI.

## Sizing rule of thumb
Heap 4-8 GB for the API workload; page cache ≥ store size (`nodes × ~15 B + rels × ~34 B + properties`),
and vector indexes ≈ `chunks × dims × 4 B × ~1.5`. At 1 M chunks × 768 dims, plan for ~4.6 GB of
vector index memory.
