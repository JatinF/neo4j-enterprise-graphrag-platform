# Deployment validation: Neo4j enterprise, single instance

Generated 2026-12-12T04:02:54.137304+00:00 · server {'name': 'Neo4j Kernel', 'version': '5.26.35', 'edition': 'enterprise'}

| Check | Result | Detail | ms |
|---|---|---|---|
| connectivity | pass | connected | 16.8 |
| TLS encryption | not tested | neo4j: unencrypted, TLS not tested | 0.0 |
| version / edition | pass | {'name': 'Neo4j Kernel', 'version': '5.26.35', 'edition': 'enterprise'} | 117.6 |
| APOC Core available | pass | 5.26.35 | 87.3 |
| migrations | pass | ['V001__core_constraints.cypher', 'V002__enterprise_constraints.cypher', 'V003__search_indexes.cypher'] | 1864.0 |
| indexes online | pass | 19 online | 95.1 |
| write round trip (seed isolated tenant) | pass | {'run_id': 'run-20261212T040241-b9e0f6', 'questions': 88} | 7996.4 |
| Text2Cypher templates on target database | pass | 88/88 exact | 3363.5 |
| query latency (client → database round trip) | pass | {'p50_ms': 22.0, 'max_ms': 26.6} | 436.3 |
| cleanup | pass | done | 552.0 |
