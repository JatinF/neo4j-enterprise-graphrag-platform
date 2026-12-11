# GraphRAG adoption maturity model

| Level | Name | Capabilities | Typical evidence | Next step |
|---|---|---|---|---|
| 0 | Search | Keyword / BM25 search | Users export data to spreadsheets to answer relational questions | Collect failing questions |
| 1 | Vector RAG | Chunk embeddings, chatbot answers | Good single-document answers, hallucinated relationships | Add full-text + RRF (hybrid) and measure |
| 2 | Lexical graph | Documents and chunks linked to extracted entities | Citations to entities, basic entity pages | Entity resolution with measured precision and recall |
| 3 | Domain graph | Curated ontology, resolved entities, structured sources merged | Multi-hop answers with evidence paths | Text2Cypher with guardrails; benchmark vs RAG |
| 4 | Governed GraphRAG | RBAC, audit, tenant isolation, evaluation in CI, SLOs | Security sign-off, regression-tested answer quality | Agentic routing, GDS-derived signals |
| 5 | Graph intelligence platform | Agents act on graph insights; GDS features feed ML; many use cases share one graph | Business KPIs tied to the graph; reuse across teams | Product operating model, chargeback |

This repository implements levels 1-4 end to end. Level 5 is an operating-model change, not a feature.

## Assessing a customer
Place them by the *lowest* level whose evidence they can show. Teams commonly claim level 3 while
missing entity resolution metrics (level 2), which is the usual root cause of wrong multi-hop answers.
