# Observability

| Signal | Source | Where |
|---|---|---|
| Traces | OpenTelemetry (`telemetry.py`): FastAPI auto-instrumentation + `graphrag.retrieve` / `graphrag.explain` spans | `opentelemetry/collector.yaml` → Jaeger |
| Metrics | `/metrics`: query latency histogram, queries by strategy/outcome, guardrail blocks by code, ungrounded answers, RBAC denials, uptime | `prometheus/prometheus.yml` |
| Alerts | Latency SLO, guardrail spike, ungrounded answers, RBAC denial spike, API down | `prometheus/alerts.yml` (each links to a run-book) |
| Dashboards | GraphRAG overview (8 panels) | `grafana/dashboards/graphrag-overview.json` |
| Audit | Append-only JSON lines per request (`audit_id` in every response) | `AUDIT_LOG_PATH` → SIEM |

```bash
pip install -e ".[observability]"
docker compose --profile observability up -d   # collector, Jaeger :16686, Prometheus :9090, Grafana :3000
```

The collector deletes question text from spans before export. CI validates every config:
`promtool check config/rules`, `otelcol validate`, and dashboard JSON schema checks. A smoke test also
scrapes `/metrics` and checks that the histogram is well formed.
