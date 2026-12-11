# Graph vs vector vs relational: which store for which question?

| Question shape | Example | Best fit | Why |
|---|---|---|---|
| Find similar text | "Find reports about adverse liver effects" | Vector (+ full-text) | Semantic similarity over chunks |
| Exact filter / aggregate over one table | "Total transaction value by month" | Relational / warehouse | Columnar scans, SQL aggregates |
| Fixed-depth join across 2 tables | "Accounts of customer X" | Relational or graph | Either is fine |
| Variable-depth relationships | "Customers who own X through any number of companies" | Graph | Recursive joins become costly and hard to express |
| Path and evidence | "Why is account A linked to flagged transaction T?" | Graph | Paths are first-class results |
| Cross-document aggregation | "Which organisations research medication M?" | Graph (or SQL over extracted facts) | Top-k retrieval truncates the answer set |
| Conflict / consensus | "Which studies disagree on M for C?" | Graph with reified findings | Needs structure across documents |
| Network patterns | Rings, communities, central intermediaries | Graph + GDS | Algorithms over topology |

## Measured in this repository
Multi-hop F1: vector RAG 0.17-0.20 (hashing and neural embeddings) vs graph traversal 1.00. Single-hop
lookups are near-equal for retrieval but vector top-k still returns extra entities. Neural embeddings
improved vector RAG overall but not on multi-hop questions: the limit is structural.

## Recommended pattern
Not either/or: keep the warehouse as the system of record, project the connected subset into the
graph, and store chunk embeddings inside the graph so one query can combine similarity and traversal
(R2 + R3). Use SQL for reporting, the graph for relationship questions, vectors for recall.
