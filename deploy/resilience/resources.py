"""Join `docker stats` samples of the Neo4j container to the concurrency levels of a scale-eval run.

    python deploy/resilience/resources.py out/scalability/summary.json stats.csv

stats.csv lines: epoch_seconds,cpu_percent,memory_usage
"""

from __future__ import annotations

import json
import statistics
import sys
from pathlib import Path

summary = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
samples = []
for line in Path(sys.argv[2]).read_text(encoding="utf-8").splitlines():
    at, cpu, mem = line.split(",", 2)
    samples.append((float(at), float(cpu.rstrip("%")), mem.split("/")[0].strip()))

lines = ["# Concurrency: connection pool and Neo4j resource use", "",
         f"{summary['meta'].get('runner')}; client and database share the host. CPU is docker stats percent "
         "(100 = one core).", "",
         "| Client processes | Threads | QPS | p95 ms | Errors | Pool peak | Pool mean | Neo4j CPU % mean | "
         "Neo4j memory at end |", "|---|---|---|---|---|---|---|---|---|"]
for r in summary["concurrency"]:
    if "started" not in r:  # multi-process levels have their own drivers and no timestamps
        continue
    window = [s for s in samples if r["started"] <= s[0] <= r["ended"]]
    cpu = round(statistics.fmean(s[1] for s in window)) if window else "n/a"
    lines.append(f"| {r['processes']} | {r['threads']} | {r['qps']} | {r['p95_ms']} | {r['errors']} | "
                 f"{r['pool_peak_in_use']} | {r['pool_mean_in_use']} | {cpu} | {window[-1][2] if window else 'n/a'} |")
out = Path(sys.argv[1]).parent / "resources.md"
out.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(out.read_text(encoding="utf-8"))
