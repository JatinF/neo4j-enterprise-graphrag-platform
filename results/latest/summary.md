# Benchmark results: conventional RAG vs GraphRAG

Generated 2026-12-11T06:39:38.607171+00:00 · Neo4j 5.26.35 enterprise · embedder `hashing-256` · errors: 0

## Overall (all questions)

| Strategy | n | Precision | Recall | F1 | Exact | MRR | nDCG@10 | p50 ms | p95 ms |
|---|---|---|---|---|---|---|---|---|---|
| R1 Vector RAG (baseline) | 163 | 0.164 | 0.397 | 0.188 | 0.018 | 0.436 | 0.388 | 2.9 | 5.3 |
| R2 Hybrid RAG (vector + full-text, RRF) | 163 | 0.145 | 0.441 | 0.184 | 0.000 | 0.439 | 0.405 | 6.5 | 12.4 |
| R3 GraphRAG local expansion | 163 | 0.635 | 0.518 | 0.505 | 0.411 | 0.656 | 0.535 | 8.8 | 16.9 |
| R4 Text2Cypher (template catalogue) | 163 | 0.668 | 0.668 | 0.666 | 0.632 | 0.686 | 0.668 | 6.2 | 27.2 |
| R6 GraphRAG router | 163 | 0.671 | 0.676 | 0.670 | 0.632 | 0.690 | 0.673 | 6.1 | 16.4 |

## F1 by question category

| Strategy | aggregation | comparison | multi_hop | single_hop |
|---|---|---|---|---|
| R1 Vector RAG (baseline) | 0.294 | 0.017 | 0.071 | 0.398 |
| R2 Hybrid RAG (vector + full-text, RRF) | 0.349 | 0.028 | 0.080 | 0.345 |
| R3 GraphRAG local expansion | 0.291 | 0.018 | 0.376 | 1.000 |
| R4 Text2Cypher (template catalogue) | 0.281 | 0.000 | 0.733 | 1.000 |
| R6 GraphRAG router | 0.291 | 0.018 | 0.733 | 1.000 |

## F1 by domain

| Strategy | healthcare | finance |
|---|---|---|
| R1 Vector RAG (baseline) | 0.163 | 0.224 |
| R2 Hybrid RAG (vector + full-text, RRF) | 0.159 | 0.220 |
| R3 GraphRAG local expansion | 0.437 | 0.602 |
| R4 Text2Cypher (template catalogue) | 0.428 | 1.000 |
| R6 GraphRAG router | 0.433 | 1.000 |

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
