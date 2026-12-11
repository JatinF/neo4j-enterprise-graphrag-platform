# Business case: <use case name>

**Sponsor:** <name, role> · **Prepared by:** <solutions architect> · **Date:** <date>

## 1. Problem and current state
- Workflow, users and volume: <analysts, tasks/year>
- Current time per task and pain points: <measured baseline>
- Cost of late or wrong answers: <incidents, findings, losses>

## 2. Proposed solution
Governed knowledge graph on Neo4j with GraphRAG retrieval, citations and RBAC. Scope: sources
<list>, question set <n questions>, users <groups>.

## 3. Evidence
- PoC results vs baseline (`graphrag benchmark` on the customer question set): <table>
- Time-and-motion results: <minutes before/after, n users>

## 4. Financials (from `roi_calculator.py` / `tco_calculator.py`)

| | Year 1 | Year 2 | Year 3 | Total |
|---|---|---|---|---|
| Benefits | | | | |
| Costs (TCO) | | | | |
| Net | | | | |

NPV: <x> · ROI: <x %> · Payback: <months>
Sensitivity: half the time saving → <ROI %>; no risk benefit → <ROI %>

## 5. Risks and mitigations
Top five from `docs/customer-advisory/implementation-risk-register.md`.

## 6. Plan and decision requested
Timeline (PoC → production, `docs/playbooks/poc-to-production.md`), team, budget; decision and date.
