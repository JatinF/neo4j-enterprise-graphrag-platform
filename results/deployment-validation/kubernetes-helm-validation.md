# Deployment validation: Kubernetes (kind) + Helm

Generated 2026-12-12T04:03:41.578707+00:00

Target: kind (Kubernetes) + Helm chart + official Neo4j chart, Neo4j Community, single instance. One API replica; autoscaling, clustering and TLS are not tested.

| Check | Result | Detail | ms |
|---|---|---|---|
| liveness /healthz | pass | ok | 23.7 |
| readiness /readyz (Neo4j reachable) | pass | ready | 7.4 |
| auth enforced (no token → 401) | pass | 401 | 8.5 |
| GraphRAG query with citations | pass | 7 cited results, intent product_policies | 1089.9 |
| guardrails active | pass | WRITE_CLAUSE | 8.6 |
| Prometheus metrics | pass | histogram exported | 11.0 |
| all pods Running | pass | graphrag-0=Running, graphrag-api-79945cddb8-wlgxf=Running | 0.0 |
