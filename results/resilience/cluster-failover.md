# Neo4j Enterprise cluster failover

Generated 2026-12-12T04:34:35.027335+00:00

Three primaries in Docker containers on one CI runner (evaluation licence). Not a multi-host or multi-zone deployment; no TLS.

| Check | Result | Detail |
|---|---|---|
| cluster formed | pass | 3 servers enabled, database neo4j online on 3 members, 1 writer |
| platform migrations and seed on cluster | pass | 1678 entities written |
| writer failover | pass | killed server1; server2 became writer |
| no acknowledged write lost | pass | 100 acknowledged, 0 missing |
| killed server rejoins | pass | server1 online again |
| writes refused without quorum | pass | 2 of 3 servers down: TransientError |
| writes resume after quorum restored | pass | 0 acknowledged writes missing |

| Measurement | Value |
|---|---|
| writer kill to next acknowledged write (s) | 22.1 |
