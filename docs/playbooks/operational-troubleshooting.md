# Operational troubleshooting run-book

| Symptom | Likely cause | Diagnose | Fix |
|---|---|---|---|
| `/readyz` 503 | Neo4j unreachable or auth failed | API logs; `cypher-shell 'RETURN 1'` from the pod | Check secret, NetworkPolicy, Aura IP allow-list |
| Vector search returns nothing | Index not ONLINE or dimension mismatch | `SHOW INDEXES YIELD name, state, options` | `CALL db.awaitIndexes()`; align `EMBED_DIM`; re-embed |
| Answers missing an entity the user can see in the data | Linker missed the name (alias or typo) | `POST /v1/cypher/generate` shows linked entities | Add alias (`aliases`/`aliases_text`), check ER cluster |
| Correct entity, wrong answer set | Template or generated Cypher logic | Inspect `cypher` in the response; run it in Browser with `PROFILE` | Fix template; add question to the regression set |
| Many `guardrail` warnings | LLM writing unsafe or unbounded queries | `guardrail_codes` in audit log | Strengthen few-shot examples; add template for the intent |
| Slow queries (p95 up) | Label scans, unbounded expansion, cartesian products | `graphrag profile`; Neo4j query log | Anchor on indexed properties; bound and type paths |
| Duplicate nodes after re-ingest | Missing or changed identity key | `MATCH (e:Entity) WITH e.tenant_id+e.id AS k, count(*) AS c WHERE c>1 RETURN k` | Restore constraints (V001/V002); merge duplicates |
| Community search stale | GDS enrichment not rerun after ingest | `MATCH (c:Community) RETURN max(c.size), count(c)` | `graphrag enrich` after each major load |
| Groundedness < 1 | Results without chunk mentions | `claims[].citation_ids` empty | Ensure documents mention entities; lexical graph rebuilt |
| LLM cost spike | Template coverage dropped; retries | `/metrics` counts per strategy; audit log | Add templates for new top intents; cap retries |

## Routine operations
- **Re-ingest a source:** run the pipeline; unchanged chunks are skipped by content hash.
- **Roll back a pipeline run:** `MATCH (n {pipeline_run_id: $run}) DETACH DELETE n` on nodes created by
  that run only (check `version` first), then re-run the previous version.
- **Rotate secrets:** update the secret store, restart API pods; Neo4j password via `ALTER USER`.
