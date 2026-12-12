# Benchmark results: conventional RAG vs GraphRAG

Generated 2026-12-11T08:41:24.454520+00:00 · Neo4j 5.26.35 enterprise · embedder `sentence-transformers-384` · errors: 0

## Overall (all questions)

| Strategy | n | Precision | Recall | F1 | Exact | MRR | nDCG@10 | p50 ms | p95 ms |
|---|---|---|---|---|---|---|---|---|---|
| R1 Vector RAG (baseline) | 163 | 0.264 | 0.720 | 0.347 | 0.012 | 0.703 | 0.674 | 32.8 | 48.4 |
| R2 Hybrid RAG (vector + full-text, RRF) | 163 | 0.254 | 0.738 | 0.339 | 0.012 | 0.728 | 0.709 | 34.7 | 49.5 |
| R3 GraphRAG local expansion | 163 | 0.782 | 0.835 | 0.684 | 0.534 | 0.893 | 0.793 | 23.3 | 33.6 |
| R4 Text2Cypher (template catalogue) | 163 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 17.9 | 63.2 |
| R6 GraphRAG router | 163 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 18.0 | 32.1 |

## F1 by question category

| Strategy | aggregation | comparison | multi_hop | single_hop |
|---|---|---|---|---|
| R1 Vector RAG (baseline) | 0.645 | 0.533 | 0.198 | 0.378 |
| R2 Hybrid RAG (vector + full-text, RRF) | 0.688 | 0.535 | 0.195 | 0.336 |
| R3 GraphRAG local expansion | 1.000 | 0.411 | 0.471 | 1.000 |
| R4 Text2Cypher (template catalogue) | 1.000 | 1.000 | 1.000 | 1.000 |
| R6 GraphRAG router | 1.000 | 1.000 | 1.000 | 1.000 |

## F1 by domain

| Strategy | healthcare | finance |
|---|---|---|
| R1 Vector RAG (baseline) | 0.456 | 0.195 |
| R2 Hybrid RAG (vector + full-text, RRF) | 0.440 | 0.198 |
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
