# LLM-generated Cypher evaluation

Model `ollama:qwen2.5-coder:3b` · Neo4j 5.26.35 enterprise · templates **disabled** · few-shot examples exclude the question's own intent (leave-one-intent-out)

| Phrasing | n | Executed | First try | Guardrail blocks | F1 | Exact | Mean attempts | p50 ms |
|---|---|---|---|---|---|---|---|---|
| original | 18 | 0.889 | 0.667 | 0.111 | 0.278 | 0.278 | 1.67 | 11064 |
| unseen | 18 | 0.889 | 0.556 | 0.056 | 0.111 | 0.111 | 1.83 | 11674 |

## By category

| Phrasing | Category | n | Executed | F1 | Exact |
|---|---|---|---|---|---|
| original | aggregation | 3 | 1.0 | 0.0 | 0.0 |
| original | comparison | 3 | 1.0 | 0.0 | 0.0 |
| original | multi_hop | 6 | 0.667 | 0.333 | 0.333 |
| original | single_hop | 6 | 1.0 | 0.5 | 0.5 |
| unseen | aggregation | 3 | 1.0 | 0.0 | 0.0 |
| unseen | comparison | 3 | 1.0 | 0.0 | 0.0 |
| unseen | multi_hop | 6 | 0.833 | 0.333 | 0.333 |
| unseen | single_hop | 6 | 0.833 | 0.0 | 0.0 |

Guardrail rejections by code: `{'UNBOUNDED_PATH': 6, 'TENANT_SCOPE': 3}`

Executed = produced a query that passed the guardrails and EXPLAIN plan checks and ran. Generated queries are in `per_question.jsonl`.
