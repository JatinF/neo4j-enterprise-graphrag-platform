# PostgreSQL to Neo4j migration and change data capture

Generated 2026-12-12T04:34:53.571822+00:00

PostgreSQL 16, Debezium 3.0, Kafka 3.9 (one broker) and Neo4j 5 Enterprise in containers on a CI runner. Small synthetic CRM dataset; a functional test, not a throughput benchmark.

| Check | Result | Detail |
|---|---|---|
| initial migration reconciles row for row | pass | 1000 customers, 200 organizations, 1000 ownership; 2200 events |
| live insert reaches the graph | pass | 2 events; 1001 customers, 200 organizations, 1001 ownership |
| live update reaches the graph | pass | 2 events; 1001 customers, 200 organizations, 1001 ownership |
| live delete reaches the graph | pass | 3 events; 1000 customers, 200 organizations, 999 ownership |
| consumer restart catches up from committed offsets | pass | 9 events after restart |
| full replay is idempotent | pass | 2216 events replayed; graph matches source |

| Measurement | Value |
|---|---|
| initial load: events applied per second | 116.7 |
| source commit to last event applied, worst of 3 (s) | 0.5 |
