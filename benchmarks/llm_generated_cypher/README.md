# LLM-generated Cypher evaluation

Text2Cypher with the **template catalogue disabled**. The question's own intent is removed from the
few-shot examples (leave-one-intent-out), so the model has to write a query pattern it has not seen.
Every query goes through the production guardrails, EXPLAIN-plan checks and up to two self-repair
attempts. Both original and unseen phrasings are evaluated.

```bash
LLM_PROVIDER=ollama LLM_MODEL=qwen2.5-coder:7b graphrag cypher-eval --per-category 3
```

Metrics: executed rate (a query passed guardrails and ran), first-try rate, guardrail block rate,
answer-set F1 and exact match against generator ground truth, mean attempts, latency.

Results (CI, open model on Ollama, no API key): [`results/summary.md`](results/summary.md). Generated
queries for every question: `results/per_question.jsonl`.
