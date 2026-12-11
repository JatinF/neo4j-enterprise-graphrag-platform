# Enterprise graph readiness assessment

Score each dimension 1-5. Total ≥ 28: proceed to PoC. 20-27: proceed with named mitigations.
< 20: fix the gaps first (or recommend hybrid RAG, R2, without a graph).

| # | Dimension | 1 (not ready) | 3 (partial) | 5 (ready) | Score |
|---|---|---|---|---|---|
| 1 | Use-case fit | Questions are single-document lookups | Some multi-hop questions | Core questions are relational / multi-hop / aggregate | |
| 2 | Question set | None collected | 10-20 informal | 30+ with accepted answers | |
| 3 | Entity identity | No identifiers, heavy duplication | Partial keys | Stable keys or proven ER approach | |
| 4 | Data access | Not yet approved | Sample extracts | Pipelines approved to source systems | |
| 5 | Document quality | Scans, no text | Mixed | Machine-readable, consistent structure | |
| 6 | Security model | Undefined | Roles known, not mapped | Roles + property rules mapped to IdP groups | |
| 7 | LLM policy | Undecided | One provider approved in principle | Approved provider/endpoint with data terms | |
| 8 | Sponsorship | None | Technical sponsor | Business owner with budget and KPI | |
| 9 | Team | No graph skills | One trained engineer | Engineers + SME time committed | |
| 10 | Operations | No owner | Platform team aware | Run-book owner, monitoring stack available | |

## Red flags that stop a PoC
- No business owner who will use the answers.
- Questions cannot be written down with expected answers (nothing to measure).
- Regulated data with no approved LLM path *and* no willingness to run a local model.

## Output
A one-page summary: score per dimension, three mitigations, recommended scope (use case, data
sources, question set) and go/no-go for the 6-week PoC.
