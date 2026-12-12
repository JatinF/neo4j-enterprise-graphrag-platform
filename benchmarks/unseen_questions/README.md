# Unseen-question evaluation

Every benchmark question is reworded with a held-out phrasing (`datagen/paraphrase.py`). A unit test
asserts that **no paraphrase matches any Text2Cypher template**, so the platform cannot use its
template catalogue and must generalise: router fallbacks to graph expansion, hybrid and vector retrieval.

```bash
graphrag benchmark --unseen --out results/unseen-question-evaluation
```

Results (CI, Neo4j Enterprise): [`results/summary.md`](../../results/unseen-question-evaluation/summary.md). LLM-generated Cypher on
the same unseen phrasings: [`../llm_generated_cypher`](../llm_generated_cypher).
