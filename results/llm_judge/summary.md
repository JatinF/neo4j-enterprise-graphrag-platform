# LLM answer evaluation: RAGAS-style metrics + LLM-as-judge

Generator `ollama:qwen2.5:1.5b` · judge `ollama:qwen2.5:3b` · Neo4j 5.26.35 enterprise · embedder `hashing-256` · 84 answers

| Strategy | n | Faithfulness | Answer relevancy | Judge correctness | Context recall | Answer recall | Answer F1 |
|---|---|---|---|---|---|---|---|
| Vector RAG (baseline) | 42 | 0.512 | 0.461 | 0.330 | 0.653 | 0.469 | 0.416 |
| GraphRAG router | 42 | 0.658 | 0.611 | 0.584 | 1.000 | 0.513 | 0.510 |

## Judge correctness by category

| Strategy | Category | n | Judge correctness | Context recall |
|---|---|---|---|---|
| GraphRAG router | aggregation | 7 | 0.234 | 1.000 |
| GraphRAG router | comparison | 7 | 0.345 | 1.000 |
| GraphRAG router | multi_hop | 14 | 0.690 | 1.000 |
| GraphRAG router | single_hop | 14 | 0.774 | 1.000 |
| Vector RAG (baseline) | aggregation | 7 | 0.071 | 0.531 |
| Vector RAG (baseline) | comparison | 7 | 0.357 | 0.575 |
| Vector RAG (baseline) | multi_hop | 14 | 0.107 | 0.440 |
| Vector RAG (baseline) | single_hop | 14 | 0.669 | 0.966 |

## Judge calibration against ground truth

- Agreement (judge correctness ≥ 0.5 vs deterministic answer F1 ≥ 0.5): **0.702**
- Cohen's κ: **0.405**
- Judge JSON parse rate: 1.0

Context recall and answer recall/F1 are deterministic (gold entity names in text); faithfulness, relevancy and correctness come from the judge. A small open model is used so the run needs no API key; set `JUDGE_PROVIDER`/`JUDGE_MODEL` to use a stronger judge.
