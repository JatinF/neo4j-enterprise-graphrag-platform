# Concurrency

Router query mix (Text2Cypher templates with fallbacks) on the largest scale · 15.0 s per level · Neo4j 5.26.35 enterprise · single GitHub-hosted runner (client and database share 4 vCPU)

| Threads | Requests | Errors | QPS | p50 ms | p95 ms | p99 ms |
|---|---|---|---|---|---|---|
| 1 | 1752 | 0 | 116.8 | 8.1 | 13.9 | 20.3 |
| 4 | 2274 | 0 | 151.4 | 26.3 | 40.0 | 47.6 |
| 16 | 1945 | 0 | 128.9 | 124.5 | 209.6 | 243.7 |
| 32 | 1822 | 0 | 120.4 | 272.4 | 447.7 | 518.2 |
