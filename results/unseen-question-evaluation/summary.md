# Benchmark results: conventional RAG vs GraphRAG

Generated 2026-12-12T03:59:25.411455+00:00 · Neo4j 5.26.35 enterprise · embedder `hashing-256` · errors: 0

## Overall (all questions)

| Strategy | n | Precision | Recall | F1 | Exact | MRR | nDCG@10 | p50 ms | p95 ms |
|---|---|---|---|---|---|---|---|---|---|
| R1 Vector RAG (baseline) | 163 | 0.179 | 0.457 | 0.214 | 0.012 | 0.483 | 0.443 | 11.9 | 36.4 |
| R2 Hybrid RAG (vector + full-text, RRF) | 163 | 0.285 | 0.658 | 0.338 | 0.000 | 0.709 | 0.651 | 16.6 | 33.7 |
| R3 GraphRAG local expansion | 163 | 0.782 | 0.835 | 0.684 | 0.534 | 0.893 | 0.793 | 21.2 | 54.6 |
| R4 Text2Cypher (template catalogue) | 163 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 11.7 | 16.3 |
| R6 GraphRAG router | 163 | 0.782 | 0.835 | 0.684 | 0.534 | 0.893 | 0.793 | 26.8 | 40.0 |

## F1 by question category

| Strategy | aggregation | comparison | multi_hop | single_hop |
|---|---|---|---|---|
| R1 Vector RAG (baseline) | 0.082 | 0.349 | 0.123 | 0.354 |
| R2 Hybrid RAG (vector + full-text, RRF) | 0.672 | 0.547 | 0.195 | 0.335 |
| R3 GraphRAG local expansion | 1.000 | 0.411 | 0.471 | 1.000 |
| R4 Text2Cypher (template catalogue) | 0.000 | 0.000 | 0.000 | 0.000 |
| R6 GraphRAG router | 1.000 | 0.411 | 0.471 | 1.000 |

## F1 by domain

| Strategy | healthcare | finance |
|---|---|---|
| R1 Vector RAG (baseline) | 0.219 | 0.206 |
| R2 Hybrid RAG (vector + full-text, RRF) | 0.427 | 0.213 |
| R3 GraphRAG local expansion | 0.744 | 0.602 |
| R4 Text2Cypher (template catalogue) | 0.000 | 0.000 |
| R6 GraphRAG router | 0.744 | 0.602 |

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
