# Benchmark results: conventional RAG vs GraphRAG

Generated 2026-12-11T06:44:23.879023+00:00 · Neo4j 5.26.35 enterprise · embedder `hashing-256` · errors: 0

## Overall (all questions)

| Strategy | n | Precision | Recall | F1 | Exact | MRR | nDCG@10 | p50 ms | p95 ms |
|---|---|---|---|---|---|---|---|---|---|
| R1 Vector RAG (baseline) | 163 | 0.281 | 0.564 | 0.308 | 0.031 | 0.601 | 0.532 | 6.5 | 13.6 |
| R2 Hybrid RAG (vector + full-text, RRF) | 163 | 0.301 | 0.721 | 0.367 | 0.018 | 0.731 | 0.688 | 15.0 | 20.7 |
| R3 GraphRAG local expansion | 163 | 0.782 | 0.835 | 0.684 | 0.534 | 0.893 | 0.793 | 20.6 | 50.7 |
| R4 Text2Cypher (template catalogue) | 163 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 15.1 | 57.3 |
| R6 GraphRAG router | 163 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 13.1 | 19.3 |

## F1 by question category

| Strategy | aggregation | comparison | multi_hop | single_hop |
|---|---|---|---|---|
| R1 Vector RAG (baseline) | 0.425 | 0.450 | 0.169 | 0.418 |
| R2 Hybrid RAG (vector + full-text, RRF) | 0.656 | 0.689 | 0.216 | 0.348 |
| R3 GraphRAG local expansion | 1.000 | 0.411 | 0.471 | 1.000 |
| R4 Text2Cypher (template catalogue) | 1.000 | 1.000 | 1.000 | 1.000 |
| R6 GraphRAG router | 1.000 | 1.000 | 1.000 | 1.000 |

## F1 by domain

| Strategy | healthcare | finance |
|---|---|---|
| R1 Vector RAG (baseline) | 0.366 | 0.227 |
| R2 Hybrid RAG (vector + full-text, RRF) | 0.472 | 0.220 |
| R3 GraphRAG local expansion | 0.744 | 0.602 |
| R4 Text2Cypher (template catalogue) | 1.000 | 1.000 |
| R6 GraphRAG router | 1.000 | 1.000 |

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
