# Deployment validation: neo4j

Generated 2026-12-11T08:39:19.051644+00:00 · server {'name': 'Neo4j Kernel', 'version': '5.26.35', 'edition': 'enterprise'}

| Check | Result | Detail | ms |
|---|---|---|---|
| connectivity | pass | connected | 13.4 |
| encrypted scheme | pass | neo4j | 0.0 |
| version / edition | pass | {'name': 'Neo4j Kernel', 'version': '5.26.35', 'edition': 'enterprise'} | 86.9 |
| APOC Core available | pass | 5.26.35 | 72.1 |
| migrations | pass | ['V001__core_constraints.cypher', 'V002__enterprise_constraints.cypher', 'V003__search_indexes.cypher'] | 1918.5 |
| indexes online | pass | 19 online | 88.9 |
| write round trip (seed isolated tenant) | pass | {'run_id': 'run-20261211T083906-1e56b8', 'questions': 88} | 9256.5 |
| Text2Cypher on target database | pass | 88/88 exact | 2501.9 |
| query latency (client → database round trip) | pass | {'p50_ms': 20.1, 'max_ms': 28.3} | 409.3 |
| cleanup | pass | done | 458.1 |
