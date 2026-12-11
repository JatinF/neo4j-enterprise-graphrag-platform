# Customer demo walkthrough (15 minutes)

Setup: `docker compose up -d`, `graphrag migrate && graphrag seed && graphrag enrich`,
`graphrag token --role analyst` and paste the token into the UI (http://localhost:5173).

| Min | Step | Show | Talking point |
|---|---|---|---|
| 0-2 | Context | Architecture diagram (README) | One governed graph; LLM translates, the graph supplies the facts |
| 2-5 | Multi-hop question (finance) | "Which accounts have direct or indirect relationships with flagged Transaction …?" → **RAG vs GraphRAG** button | Vector RAG returns a few similar profiles; GraphRAG returns the full network with paths |
| 5-7 | Evidence | Evidence subgraph and citations panel; Cypher inspector | Every claim is traceable; auditors can rerun the query |
| 7-9 | Conflicting evidence (healthcare) | "What conflicting evidence exists for Medication … in Condition …?" | Findings are modelled explicitly; a disagreement is a query, not a hope |
| 9-11 | Security | Switch to a `viewer` token → restricted properties disappear; try `/v1/cypher/validate` with `DETACH DELETE` | Defence in depth: Neo4j RBAC + API redaction + guardrails |
| 11-13 | Evidence it works | `results/latest/summary.md`, unseen-question and LLM-Cypher results | Measured, including where GraphRAG does not help |
| 13-15 | Path to production | PoC success criteria, ROI calculator | Agree questions and targets for a 6-week PoC |

Reset between demos: `graphrag seed` (idempotent).
