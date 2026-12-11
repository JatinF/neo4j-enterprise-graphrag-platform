# LLM answer evaluation: RAGAS-style metrics + LLM-as-judge

Generator `ollama:qwen2.5:1.5b` · judge `ollama:qwen2.5:3b` · Neo4j 5.26.35 enterprise · embedder `hashing-256` · 48 answers

| Strategy | n | Faithfulness | Answer relevancy | Judge correctness | Context recall | Answer recall | Answer F1 |
|---|---|---|---|---|---|---|---|
| Vector RAG (baseline) | 24 | 0.577 | 0.539 | 0.390 | 0.668 | 0.452 | 0.471 |
| GraphRAG router | 24 | 0.615 | 0.577 | 0.554 | 1.000 | 0.501 | 0.511 |

## Judge correctness by category

| Strategy | Category | n | Judge correctness | Context recall |
|---|---|---|---|---|
| GraphRAG router | aggregation | 4 | 0.259 | 1.000 |
| GraphRAG router | comparison | 4 | 0.562 | 1.000 |
| GraphRAG router | multi_hop | 8 | 0.500 | 1.000 |
| GraphRAG router | single_hop | 8 | 0.750 | 1.000 |
| Vector RAG (baseline) | aggregation | 4 | 0.050 | 0.500 |
| Vector RAG (baseline) | comparison | 4 | 0.537 | 0.839 |
| Vector RAG (baseline) | multi_hop | 8 | 0.125 | 0.375 |
| Vector RAG (baseline) | single_hop | 8 | 0.752 | 0.958 |

## Judge calibration against ground truth

- Agreement (judge correctness ≥ 0.5 vs deterministic answer F1 ≥ 0.5): **0.75**
- Cohen's κ: **0.492**
- Judge JSON parse rate: 1.0

Context recall and answer recall/F1 are deterministic (gold entity names in text); faithfulness, relevancy and correctness come from the judge. A small open model is used so the run needs no API key; set `JUDGE_PROVIDER`/`JUDGE_MODEL` to use a stronger judge.
