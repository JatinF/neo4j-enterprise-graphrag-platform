"""Smoke tests against the API deployed on Kubernetes (port-forwarded to localhost:8000)."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

import httpx

API = "http://localhost:8000"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/deployment-validation")
    a = ap.parse_args()
    h = {"Authorization": f"Bearer {os.environ['TOKEN'].strip()}"}
    checks = []

    def rec(name, fn):
        t0 = time.perf_counter()
        try:
            detail = fn()
            checks.append({"check": name, "ok": True, "detail": detail, "ms": round((time.perf_counter() - t0) * 1000, 1)})
        except Exception as e:
            checks.append({"check": name, "ok": False, "detail": f"{type(e).__name__}: {e}"[:300],
                           "ms": round((time.perf_counter() - t0) * 1000, 1)})

    def ok(r, code=200):
        if r.status_code != code:
            raise AssertionError(f"{r.status_code}: {r.text[:200]}")
        return r

    rec("liveness /healthz", lambda: ok(httpx.get(f"{API}/healthz")).json()["status"])
    rec("readiness /readyz (Neo4j reachable)", lambda: ok(httpx.get(f"{API}/readyz")).json()["status"])
    rec("auth enforced (no token → 401)", lambda: ok(httpx.post(f"{API}/v1/query", json={
        "domain": "finance", "question": "abc def"}), 401).status_code)

    def query():
        r = ok(httpx.post(f"{API}/v1/query", headers=h, timeout=60, json={
            "domain": "finance", "question": "Which policies govern the Current Account product?"})).json()
        assert r["intent"] == "product_policies" and r["claims"] and r["groundedness"] == 1.0, r
        return f"{len(r['claims'])} cited results, intent {r['intent']}"

    rec("GraphRAG query with citations", query)

    def guard():
        r = ok(httpx.post(f"{API}/v1/cypher/validate", headers=h, json={"cypher": "MATCH (n) DETACH DELETE n"})).json()
        assert r["allowed"] is False
        return r["code"]

    rec("guardrails active", guard)

    def metrics():
        t = ok(httpx.get(f"{API}/metrics")).text
        assert "graphrag_query_latency_ms_bucket" in t
        return "histogram exported"

    rec("Prometheus metrics", metrics)
    pods = subprocess.run(["kubectl", "-n", "graphrag", "get", "pods", "-o", "json"], capture_output=True, text=True)
    if pods.returncode == 0:
        items = json.loads(pods.stdout)["items"]
        rec("all pods Running", lambda: ", ".join(
            f"{p['metadata']['name']}={p['status']['phase']}" for p in items) if all(
            p["status"]["phase"] == "Running" for p in items) else (_ for _ in ()).throw(AssertionError("not running")))
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    report = {"target": "kind (Kubernetes) + Helm chart + official Neo4j chart, Neo4j Community, single instance",
              "generated_at": datetime.now(UTC).isoformat(), "checks": checks, "passed": all(c["ok"] for c in checks)}
    (out / "kubernetes-helm-validation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    lines = ["# Deployment validation: Kubernetes (kind) + Helm", "", f"Generated {report['generated_at']}", "",
             f"Target: {report['target']}. One API replica; autoscaling, clustering and TLS are not tested.", "",
             "| Check | Result | Detail | ms |", "|---|---|---|---|"]
    lines += [f"| {c['check']} | {'pass' if c['ok'] else 'FAIL'} | {str(c['detail'])[:120]} | {c['ms']} |" for c in checks]
    (out / "kubernetes-helm-validation.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
