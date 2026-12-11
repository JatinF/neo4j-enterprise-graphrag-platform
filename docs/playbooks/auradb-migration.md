# Migrating to AuraDB

Applies when moving from a self-managed Neo4j (Docker/Kubernetes) to AuraDB.

## 1. Compatibility check
- **Plugins:** AuraDB provides APOC Core; other APOC procedures and custom plugins are not
  available. This platform's runtime uses plain Cypher; `resolution.resolve_in_graph_cypher` uses
  `apoc.refactor.mergeNodes` (APOC Core, verify on your tier).
- **GDS:** use Aura Graph Analytics (serverless sessions) instead of in-database GDS procedures; port
  `gds.py` projections to a session.
- **Constraints:** NODE KEY and type constraints run on Aura (set `NEO4J_EDITION=aura`).
- **Vector indexes:** supported; dimensions must match `EMBED_DIM`.
- **RBAC:** fine-grained property rules depend on the Aura tier; otherwise rely on API redaction.

## 2. Move the data
Small or medium graphs: create the Aura instance → `graphrag migrate` → re-run ingestion (idempotent,
the preferred route because it also validates pipelines). Large graphs: `neo4j-admin database dump`
from the source, upload via the Aura console or `neo4j-admin database upload`, then
`graphrag migrate` to add anything missing.

## 3. Cut over
1. `.env.aura.example` → `NEO4J_URI=neo4j+s://<id>.databases.neo4j.io`.
2. Run the integration tests and `graphrag benchmark` against Aura; compare with the last
   self-managed results (answers should be identical, latency may differ).
3. Switch API configuration, monitor p95 latency and error rate, keep the old instance read-only for
   the rollback window.

## 4. Afterwards
Delete self-managed backups per retention policy; update the run-book (no OS/JVM operations; use
Aura metrics and logs integrations).
