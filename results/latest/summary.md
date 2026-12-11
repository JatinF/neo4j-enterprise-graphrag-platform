# Benchmark results: conventional RAG vs GraphRAG

Generated 2026-12-11T06:34:38.575716+00:00 · Neo4j 5.26.35 enterprise · embedder `hashing-256` · errors: 0

## Overall (all questions)

| Strategy | n | Precision | Recall | F1 | Exact | MRR | nDCG@10 | p50 ms | p95 ms |
|---|---|---|---|---|---|---|---|---|---|
| R1 Vector RAG (baseline) | 163 | 0.184 | 0.402 | 0.199 | 0.025 | 0.437 | 0.384 | 6.1 | 10.1 |
| R2 Hybrid RAG (vector + full-text, RRF) | 163 | 0.148 | 0.431 | 0.187 | 0.000 | 0.448 | 0.402 | 12.6 | 19.0 |
| R3 GraphRAG local expansion | 163 | 0.642 | 0.531 | 0.514 | 0.411 | 0.660 | 0.538 | 12.2 | 25.3 |
| R4 Text2Cypher (template catalogue) | 163 | 0.670 | 0.667 | 0.667 | 0.632 | 0.676 | 0.664 | 13.3 | 65.4 |
| R6 GraphRAG router | 163 | 0.675 | 0.684 | 0.674 | 0.632 | 0.682 | 0.671 | 10.1 | 21.3 |

## F1 by question category

| Strategy | aggregation | comparison | multi_hop | single_hop |
|---|---|---|---|---|
| R1 Vector RAG (baseline) | 0.312 | 0.030 | 0.078 | 0.410 |
| R2 Hybrid RAG (vector + full-text, RRF) | 0.323 | 0.025 | 0.083 | 0.360 |
| R3 GraphRAG local expansion | 0.302 | 0.041 | 0.385 | 1.000 |
| R4 Text2Cypher (template catalogue) | 0.283 | 0.000 | 0.733 | 1.000 |
| R6 GraphRAG router | 0.302 | 0.041 | 0.733 | 1.000 |

## F1 by domain

| Strategy | healthcare | finance |
|---|---|---|
| R1 Vector RAG (baseline) | 0.179 | 0.226 |
| R2 Hybrid RAG (vector + full-text, RRF) | 0.164 | 0.220 |
| R3 GraphRAG local expansion | 0.451 | 0.602 |
| R4 Text2Cypher (template catalogue) | 0.428 | 1.000 |
| R6 GraphRAG router | 0.441 | 1.000 |

## Entity resolution (771 entities, 1222 records with injected variants)

| Threshold | Precision | Recall | F1 |
|---|---|---|---|
| 0.75 | 0.666 | 0.896 | 0.764 |
| 0.8 | 0.957 | 0.676 | 0.792 |
| 0.85 | 1.000 | 0.676 | 0.806 |
| 0.9 | 1.000 | 0.671 | 0.803 |
| 0.95 | 1.000 | 0.671 | 0.803 |

## Datasets

- **healthcare**: entities 1165, relationships 2553, documents 335, questions 95
- **finance**: entities 7669, relationships 24056, documents 1042, questions 68

Gold answers come from the synthetic generators' injected ground truth. R4 uses the curated template catalogue with in-distribution phrasing, so treat it as an upper bound for LLM-generated Cypher.
