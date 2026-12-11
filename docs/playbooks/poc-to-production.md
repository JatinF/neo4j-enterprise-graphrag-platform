# From PoC to production

## Gate review (end of PoC)
- Success criteria met or conditionally met with fixes.
- Security architecture approved (RBAC mapping, LLM data flow, audit retention).
- Operating owner named, plus a budget line for run costs (`tco_calculator.py`).

## Hardening workstreams (typically 6-10 weeks)

| Workstream | Tasks |
|---|---|
| Data | Replace extracts with governed pipelines or CDC (Kafka connector); data contracts per source; backfill strategy |
| Graph | Enterprise/Aura edition decision; NODE KEY and type constraints (V002); capacity sizing; backup and restore tested |
| Retrieval | Promote frequent LLM-generated queries to reviewed templates; regression set grows from production logs |
| Security | IdP group to role mapping; Neo4j RBAC script applied; secrets in a vault; pen test including prompt injection |
| Observability | OpenTelemetry traces, `/metrics` scraped, dashboards for latency, guardrail blocks, grounding failures, cost |
| Quality | Nightly benchmark plus llm-eval in CI; alert on F1 or faithfulness regression |
| Deployment | Helm or Terraform (`deploy/`), blue/green API, migration step in the release pipeline |
| Support | Run-book (`operational-troubleshooting.md`), on-call rota, SLOs |

## Production readiness checklist
- [ ] Migrations applied by pipeline, never by hand
- [ ] p95 latency and error-rate SLOs defined and alerting
- [ ] Restore from backup rehearsed within RTO
- [ ] Re-ingest of one source and rollback of one pipeline run (`pipeline_run_id`) rehearsed
- [ ] Access review of roles; audit log shipped to SIEM
- [ ] Cost guardrails (LLM budget alerts, template coverage of top intents)
- [ ] User training delivered (`../customer-enablement/training-guide.md`)
