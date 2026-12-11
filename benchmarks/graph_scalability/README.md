# Graph scalability benchmark

Generates both domains at scale factors 0.5×, 1×, 2× and 4× into isolated tenants and measures ingest
time and per-query p50/p95 latency for every Text2Cypher intent, graph expansion and vector search.

```bash
graphrag scale-eval --scales 0.5,1,2,4 --reps 5
```

Results: [`results/scalability`](../../results/scalability/summary.md). Runs on a GitHub-hosted runner where
client and database share 4 vCPU: treat absolute numbers as a lower bound and the *trend* as the signal.
