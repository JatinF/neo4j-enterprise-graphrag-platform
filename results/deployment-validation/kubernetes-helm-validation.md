# Deployment validation: Kubernetes (kind) + Helm

Generated 2026-12-11T08:40:25.349366+00:00

| Check | Result | Detail | ms |
|---|---|---|---|
| liveness /healthz | pass | ok | 37.4 |
| readiness /readyz (Neo4j reachable) | pass | ready | 10.6 |
| auth enforced (no token → 401) | pass | 401 | 11.3 |
| GraphRAG query with citations | pass | 7 cited results, intent product_policies | 1516.2 |
| guardrails active | pass | WRITE_CLAUSE | 11.2 |
| Prometheus metrics | pass | histogram exported | 11.6 |
| all pods Running | pass | graphrag-0=Running, graphrag-api-79945cddb8-6kl97=Running | 0.0 |
