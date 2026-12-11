# Executive architecture briefing (one page)

**Problem.** Analysts spend hours answering questions that span systems and documents: *who is
connected to this flagged transaction*, *which studies support or contradict this finding*. Chatbots
built on vector search retrieve similar text but cannot follow relationships, so they give partial
answers without evidence.

**Approach.** One governed knowledge graph on Neo4j joins structured records and document-derived
facts. Questions are answered by traversing relationships. Every answer cites its sources and shows
the path it followed. LLMs translate questions and write the summary; the graph supplies the facts.

**Evidence from the reference implementation** (synthetic data, measured in CI on Neo4j Enterprise):

| | Conventional RAG | GraphRAG |
|---|---|---|
| Multi-hop questions answered correctly (F1) | 0.17-0.20 | 1.00 (templates), see unseen-question results for new phrasings |
| Answers with complete supporting context | 67 % | 100 % |
| Evidence and citations per claim | partial | always |

**Controls.** Role-based access down to individual properties, tenant isolation, read-only
LLM-generated queries behind guardrails, full audit trail, data that never leaves the customer
boundary when local models are required.

**Investment and return.** Business case model in `business-value/`. With illustrative inputs, the
3-year ROI is 220 % (finance) and 117 % (healthcare research), with payback in 8-14 months. Validate
time-per-task in the PoC before committing.

**Decision requested.** Approve a 6-week PoC on one use case with 30-50 real questions and agreed
success criteria (`docs/playbooks/poc-success-criteria.md`).
