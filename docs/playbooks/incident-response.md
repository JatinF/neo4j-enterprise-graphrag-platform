# Incident response guide

## Severity levels

| Sev | Definition | Examples | Response | Update cadence |
|---|---|---|---|---|
| 1 | Data exposure or integrity breach | Cross-tenant result, restricted property returned, write executed by generated Cypher | Immediate; page security + on-call | 30 min |
| 2 | Service unavailable or answers systematically wrong | Neo4j down, index offline, linker returning wrong entities | 15 min | 1 h |
| 3 | Degraded | p95 latency over SLO, LLM provider errors with fallback working | 1 business hour | Daily |
| 4 | Minor | Single wrong answer, UI defect | Backlog | n/a |

## Sev-1 security playbook
1. **Contain:** set `LLM_PROVIDER=none` (templates only) or scale API to zero; revoke affected tokens.
2. **Scope:** query the audit log for the window (`/v1/admin/audit`, SIEM): subjects, questions, Cypher,
   result counts. Every response carries an `audit_id`.
3. **Reproduce** in a non-production environment with the logged Cypher; add the case to
   `tests/unit/test_guardrails.py` or the security evaluation suite.
4. **Fix and verify:** the guardrail or RBAC fix must turn the new test red→green; run the full security evaluation.
5. **Notify** per data-protection obligations; write a post-incident review within 5 days.

## Sev-2 quality playbook
1. Check `/readyz`, `SHOW INDEXES` (all ONLINE), last `PipelineRun`.
2. Compare the last benchmark in CI with the current production behaviour on the regression set.
3. Roll back the last release or pipeline run (`pipeline_run_id`) if correlated.

## Post-incident review template
- Timeline (UTC), detection source, customer impact, root cause (5 whys)
- What worked / what did not
- Actions with owners and dates; new regression tests added
