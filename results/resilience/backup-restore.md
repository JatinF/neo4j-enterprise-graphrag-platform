# Backup, restore and disaster recovery

Generated 2026-12-12T04:34:01.567327+00:00

Single Neo4j 5 Enterprise container on a CI runner (evaluation licence). The server and its data volume are destroyed; the backup survives on the runner disk. Users and roles (system database) are not part of this test.

| Check | Result | Detail |
|---|---|---|
| online backup | pass | neo4j-2026-12-12T04-33-30.backup |
| restored nodes | pass | before 5887, after 5887 |
| restored relationships | pass | before 16986, after 16986 |
| restored indexes_online | pass | before 19, after 19 |
| restored constraints | pass | before 9, after 9 |
| content hash identical | pass | 03a553e9d5483855 |
| data loss limited to writes after the backup | pass | 25 of 25 post-backup writes absent |

| Measurement | Value |
|---|---|
| online backup duration (s) | 5.1 |
| recovery time: server destroyed to verified restore (s) | 29.2 |
| recovery point | last backup (writes after it are lost) |
