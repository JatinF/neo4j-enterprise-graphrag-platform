# Implementation risk register

Likelihood (L) and impact (I) are 1-5; score = L × I. Review weekly during PoC and monthly in production.

| ID | Risk | L | I | Score | Mitigation | Early warning | Owner |
|---|---|---|---|---|---|---|---|
| R1 | Entity resolution errors create false relationships | 4 | 5 | 20 | Measure P/R on labelled sample; high-precision threshold; human review queue for grey zone | Precision < 0.95 on sample | Data lead |
| R2 | LLM-generated Cypher returns wrong but plausible results | 4 | 4 | 16 | Template catalogue for top intents; guardrails; evaluation set in CI; show Cypher to users | Unseen-question F1 drops | Architect |
| R3 | Sensitive data exposed through answers or prompts | 2 | 5 | 10 | Property RBAC in Neo4j + API redaction; PII redaction before external LLMs; local models for restricted tenants | Redaction test failures | Security |
| R4 | Question set not representative | 3 | 4 | 12 | Collect from real tickets/logs; SME sign-off on expected answers | Users ask different questions in UAT | Product owner |
| R5 | Source data refresh breaks pipelines | 3 | 3 | 9 | Idempotent MERGE, content hashes, pipeline run lineage, schema contracts | Run failure or count drift alerts | Data eng |
| R6 | Query latency degrades as graph grows | 3 | 3 | 9 | Index-anchored templates, PROFILE regression checks, bounded paths, sizing review | p95 above SLO | Platform |
| R7 | Ontology churn | 3 | 3 | 9 | Versioned ontology and migrations; additive changes preferred | Frequent breaking migrations | Architect |
| R8 | Low adoption | 3 | 4 | 12 | Embed in existing workflow (case tool, notebook); training; feedback loop | Weekly active users flat | Business owner |
| R9 | LLM cost overrun | 2 | 3 | 6 | Templates bypass LLM for top intents; caching; model tiering; budget alerts | Cost per 1k queries above model | Platform |
| R10 | Embedding model change requires re-indexing | 2 | 2 | 4 | New vector index per model, dual-run, cut over (see ADR) | Model deprecation notice | Platform |
