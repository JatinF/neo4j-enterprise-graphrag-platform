# Customer discovery questionnaire

Use in the first two workshops. Capture answers in the readiness assessment; every "unknown" becomes
an action item with an owner.

## 1. Business outcome
1. Which decision or workflow should improve? Who owns it and how is it measured today?
2. What does one unit of work cost today (hours per investigation, per literature review, per audit)?
3. What is the cost of a wrong or late answer (regulatory finding, missed risk, duplicated research)?
4. What would make this project a failure in six months?

## 2. Questions the system must answer
5. Provide 30-50 real questions users ask today, with the answers they would accept.
6. For each: how many hops (entity → entity) are needed? Does it aggregate across documents?
7. Which questions fail today with keyword search or a chatbot? Why?
8. Are there questions where users need to see *why* (evidence path, citations)?

## 3. Data
9. Systems of record (tables, owners, refresh rates, volumes) and documents (types, counts, languages).
10. Is there a stable identifier for the key entities (customer ID, LEI, NDC/product code)? If not, how
    are duplicates handled today?
11. Which data is regulated (PII, PHI, MNPI)? Residency constraints?
12. How fresh must answers be: batch daily, hourly, or streaming (CDC)?

## 4. Users and access
13. User groups, counts, and what each group may see (row-, property-, tenant-level rules).
14. Identity provider (Entra ID, Okta, Ping) and group claims available for RBAC mapping.
15. Audit requirements: what must be logged, retention period, who reviews it.

## 5. Technology constraints
16. Cloud(s) and regions; managed-service policy (is AuraDB acceptable?).
17. LLM policy: approved providers, private endpoints, on-prem models, data retention terms.
18. Existing graph, vector or search platforms, and why they are or are not sufficient.
19. Integration points: BI, case management, notebooks, existing APIs.

## 6. Delivery
20. Team: data engineers, domain SMEs, security reviewer, product owner availability.
21. Decision process and budget cycle; who signs off production?
22. Success criteria for a 6-week PoC (see `../playbooks/poc-success-criteria.md`).
