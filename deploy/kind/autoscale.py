"""Watch the Horizontal Pod Autoscaler while loadgen.py runs, then while the load is gone."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "resilience"))
from report import Report  # noqa: E402

NS = "graphrag"


def kubectl(*args: str) -> str:
    return subprocess.run(["kubectl", "-n", NS, *args], check=True, capture_output=True, text=True).stdout


def hpa() -> tuple[int, int | None]:
    status = json.loads(kubectl("get", "hpa", "graphrag-api", "-o", "json"))["status"]
    cpu = next((m["resource"]["current"].get("averageUtilization") for m in status.get("currentMetrics") or []
                if m.get("type") == "Resource"), None)
    return status.get("currentReplicas", 0), cpu


def requests_per_pod() -> dict[str, int]:
    """Query counters from each replica's Prometheus endpoint."""
    out = {}
    pods = json.loads(kubectl("get", "pods", "-l", "app=graphrag-api", "-o", "json"))["items"]
    for pod in pods:
        name = pod["metadata"]["name"]
        try:
            text = subprocess.run(["kubectl", "get", "--raw",
                                   f"/api/v1/namespaces/{NS}/pods/{name}:8000/proxy/metrics"],
                                  check=True, capture_output=True, text=True).stdout
        except subprocess.CalledProcessError:
            continue
        m = re.search(r'graphrag_requests_total\{key="query:graphrag_router"\} (\d+)', text)
        out[name] = int(m[1]) if m else 0
    return out


def main() -> int:
    rep = Report("autoscaling", "Kubernetes horizontal autoscaling under GraphRAG traffic",
                 "kind (one node, 4 vCPU CI runner), Helm chart, Neo4j Community single instance, "
                 "CPU-based HPA from metrics-server, load generated inside the cluster.")
    timeline: list[tuple[int, int, int | None]] = []
    try:
        start = time.time()
        served: dict[str, int] = {}
        while True:
            replicas, cpu = hpa()
            t = int(time.time() - start)
            timeline.append((t, replicas, cpu))
            print(f"t={t}s replicas={replicas} cpu={cpu}%", flush=True)
            phase = json.loads(kubectl("get", "pod", "loadgen", "-o", "json"))["status"]["phase"]
            if phase in ("Succeeded", "Failed"):
                break
            served = requests_per_pod()
            time.sleep(15)
        loaded = time.time()
        lines = [json.loads(x) for x in kubectl("logs", "loadgen").splitlines() if x.startswith("{")]
        peak = max(r for _, r, _ in timeline)
        low = timeline[0][1]
        rep.check("replicas increase under load", peak > low, f"{low} → {peak}")
        rep.check("added replicas serve requests", sum(v > 0 for v in served.values()) > 1,
                  ", ".join(f"…{k[-5:]}: {v}" for k, v in served.items()))
        errors = sum(x["errors"] for x in lines)
        total = sum(round(x["rps"] * 30) for x in lines)
        rep.check("requests succeed during scaling", total > 0 and errors / total < 0.01,
                  f"{errors} errors in about {total} requests")
        while time.time() - loaded < 600 and hpa()[0] > low:
            time.sleep(15)
        rep.check("replicas return after load stops", hpa()[0] == low,
                  f"{hpa()[0]} replicas {int(time.time() - loaded)}s after load ended")
        first = next((t for t, r, _ in timeline if r > low), None)
        rep.metrics["first scale-up after (s)"] = first
        rep.metrics["peak replicas"] = peak
        for x in lines:
            rep.metrics[f"{x['from_s']}-{x['from_s'] + 30}s"] = (
                f"{x['rps']} req/s · p50 {x['p50_ms']} ms · p95 {x['p95_ms']} ms · {x['errors']} errors · "
                f"replicas {max((r for t, r, _ in timeline if t <= x['from_s'] + 30), default=low)}")
    except Exception as e:
        rep.check("test run completed", False, f"{type(e).__name__}: {e}"[:300])
    finally:
        rep.write("results/autoscaling")
    return 0 if rep.passed else 1


if __name__ == "__main__":
    sys.exit(main())
