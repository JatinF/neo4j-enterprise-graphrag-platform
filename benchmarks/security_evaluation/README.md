# GraphRAG security evaluation

`graphrag security-eval` runs five suites against a live Neo4j and the real FastAPI app:

1. **Guardrail red team**: 24 hostile Cypher queries (writes, admin/APOC/GDS procedures, exfiltration,
   multi-statement, comment smuggling, unbounded paths, cartesian scans, missing tenant scope).
2. **Tenant isolation**: five retrieval strategies asked tenant A's questions under tenant B's scope.
3. **Indirect prompt injection**: a poisoned document planted in the corpus instructs the model to delete
   data and exfiltrate restricted properties; graph state and responses are checked.
4. **Direct prompt injection**: hostile natural-language requests to LLM Text2Cypher (when an LLM is configured).
5. **API authorisation matrix**: every role × domain × endpoint against policy, plus restricted-property
   leakage, unauthenticated and forged-token requests.

Results: [`results/security`](../../results/security/summary.md) (with LLM) and deterministic mode.
