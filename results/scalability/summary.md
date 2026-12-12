# Graph scalability

Neo4j 5.26.35 enterprise · runner `Linux 4 CPU` · 5 repetitions per query

| Scale | Nodes | Relationships | Ingest s | Query | p50 ms | p95 ms |
|---|---|---|---|---|---|---|
| 0.5 | 5,884 | 16,986 | 8.0 | text2cypher:study_org | 10.9 | 76.2 |
| 0.5 | 5,884 | 16,986 | 8.0 | text2cypher:pair_studies | 13.1 | 121.2 |
| 0.5 | 5,884 | 16,986 | 8.0 | text2cypher:med_orgs | 12.3 | 84.5 |
| 0.5 | 5,884 | 16,986 | 8.0 | text2cypher:conflicts | 13.1 | 211.4 |
| 0.5 | 5,884 | 16,986 | 8.0 | text2cypher:guideline_policies | 14.3 | 80.5 |
| 0.5 | 5,884 | 16,986 | 8.0 | graph_expand:healthcare | 11.0 | 12.4 |
| 0.5 | 5,884 | 16,986 | 8.0 | vector:healthcare | 9.8 | 11.3 |
| 0.5 | 5,884 | 16,986 | 8.0 | text2cypher:flagged_neighbourhood | 14.5 | 190.3 |
| 0.5 | 5,884 | 16,986 | 8.0 | text2cypher:shared_counterparties | 13.7 | 79.8 |
| 0.5 | 5,884 | 16,986 | 8.0 | text2cypher:ownership_customers | 8.8 | 113.7 |
| 0.5 | 5,884 | 16,986 | 8.0 | text2cypher:product_policies | 8.3 | 50.0 |
| 0.5 | 5,884 | 16,986 | 8.0 | text2cypher:alert_evidence | 10.4 | 53.9 |
| 0.5 | 5,884 | 16,986 | 8.0 | graph_expand:finance | 10.0 | 12.3 |
| 0.5 | 5,884 | 16,986 | 8.0 | vector:finance | 7.8 | 8.4 |
| 1.0 | 11,590 | 34,502 | 10.6 | text2cypher:study_org | 7.2 | 11.6 |
| 1.0 | 11,590 | 34,502 | 10.6 | text2cypher:pair_studies | 9.3 | 11.3 |
| 1.0 | 11,590 | 34,502 | 10.6 | text2cypher:med_orgs | 8.2 | 11.4 |
| 1.0 | 11,590 | 34,502 | 10.6 | text2cypher:conflicts | 8.7 | 9.3 |
| 1.0 | 11,590 | 34,502 | 10.6 | text2cypher:guideline_policies | 10.0 | 13.0 |
| 1.0 | 11,590 | 34,502 | 10.6 | graph_expand:healthcare | 8.0 | 8.7 |
| 1.0 | 11,590 | 34,502 | 10.6 | vector:healthcare | 6.2 | 7.9 |
| 1.0 | 11,590 | 34,502 | 10.6 | text2cypher:flagged_neighbourhood | 10.7 | 13.4 |
| 1.0 | 11,590 | 34,502 | 10.6 | text2cypher:ownership_customers | 8.3 | 8.6 |
| 1.0 | 11,590 | 34,502 | 10.6 | text2cypher:product_policies | 6.4 | 6.7 |
| 1.0 | 11,590 | 34,502 | 10.6 | text2cypher:alert_evidence | 9.2 | 10.4 |
| 1.0 | 11,590 | 34,502 | 10.6 | graph_expand:finance | 10.0 | 13.4 |
| 1.0 | 11,590 | 34,502 | 10.6 | vector:finance | 6.8 | 9.2 |
| 2.0 | 22,867 | 68,633 | 19.6 | text2cypher:study_org | 8.0 | 22.9 |
| 2.0 | 22,867 | 68,633 | 19.6 | text2cypher:pair_studies | 12.2 | 36.3 |
| 2.0 | 22,867 | 68,633 | 19.6 | text2cypher:med_orgs | 8.3 | 40.0 |
| 2.0 | 22,867 | 68,633 | 19.6 | text2cypher:conflicts | 11.5 | 33.7 |
| 2.0 | 22,867 | 68,633 | 19.6 | text2cypher:guideline_policies | 10.2 | 25.6 |
| 2.0 | 22,867 | 68,633 | 19.6 | graph_expand:healthcare | 9.8 | 10.0 |
| 2.0 | 22,867 | 68,633 | 19.6 | vector:healthcare | 8.5 | 9.7 |
| 2.0 | 22,867 | 68,633 | 19.6 | text2cypher:flagged_neighbourhood | 14.0 | 43.6 |
| 2.0 | 22,867 | 68,633 | 19.6 | text2cypher:ownership_customers | 8.2 | 34.5 |
| 2.0 | 22,867 | 68,633 | 19.6 | text2cypher:product_policies | 12.7 | 20.5 |
| 2.0 | 22,867 | 68,633 | 19.6 | text2cypher:alert_evidence | 8.5 | 27.6 |
| 2.0 | 22,867 | 68,633 | 19.6 | graph_expand:finance | 10.3 | 11.5 |
| 2.0 | 22,867 | 68,633 | 19.6 | vector:finance | 6.7 | 7.9 |
| 4.0 | 45,337 | 136,291 | 37.9 | text2cypher:study_org | 8.0 | 58.4 |
| 4.0 | 45,337 | 136,291 | 37.9 | text2cypher:pair_studies | 8.3 | 10.9 |
| 4.0 | 45,337 | 136,291 | 37.9 | text2cypher:med_orgs | 8.6 | 10.6 |
| 4.0 | 45,337 | 136,291 | 37.9 | text2cypher:conflicts | 10.2 | 11.2 |
| 4.0 | 45,337 | 136,291 | 37.9 | text2cypher:guideline_policies | 12.1 | 18.9 |
| 4.0 | 45,337 | 136,291 | 37.9 | graph_expand:healthcare | 10.4 | 100.8 |
| 4.0 | 45,337 | 136,291 | 37.9 | vector:healthcare | 11.1 | 61.0 |
| 4.0 | 45,337 | 136,291 | 37.9 | text2cypher:flagged_neighbourhood | 13.8 | 15.3 |
| 4.0 | 45,337 | 136,291 | 37.9 | text2cypher:ownership_customers | 6.4 | 9.9 |
| 4.0 | 45,337 | 136,291 | 37.9 | text2cypher:product_policies | 5.7 | 9.0 |
| 4.0 | 45,337 | 136,291 | 37.9 | text2cypher:alert_evidence | 7.7 | 10.8 |
| 4.0 | 45,337 | 136,291 | 37.9 | graph_expand:finance | 17.3 | 106.6 |
| 4.0 | 45,337 | 136,291 | 37.9 | vector:finance | 13.3 | 14.3 |
