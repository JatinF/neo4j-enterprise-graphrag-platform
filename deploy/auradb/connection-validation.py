"""Validate a live AuraDB (or any Neo4j) deployment for this platform.

Reads NEO4J_URI / NEO4J_USERNAME / NEO4J_PASSWORD (use the neo4j+s:// Aura URI). Checks connectivity,
TLS scheme, version and edition, APOC Core, vector + full-text index support, the platform migrations,
a write/read round trip in an isolated tenant, Text2Cypher on seeded data, and latency. Writes JSON and
Markdown reports.

    python deploy/auradb/connection-validation.py --out results/deployment-validation --seed-scale 0.1
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import time
from datetime import UTC, datetime
from pathlib import Path


def tls_status(uri: str) -> tuple[bool | None, str]:
    """True = encrypted, False = a target that requires TLS is not using it, None = not tested."""
    scheme = uri.split("://")[0]
    if scheme.endswith("+s"):
        return True, f"{scheme}: encrypted, certificate verified"
    if scheme.endswith("+ssc"):
        return True, f"{scheme}: encrypted, certificate NOT verified"
    if "databases.neo4j.io" in uri:
        return False, f"{scheme}: AuraDB requires neo4j+s://"
    return None, f"{scheme}: unencrypted, TLS not tested"


def label(ok: bool | None) -> str:
    return "not tested" if ok is None else "pass" if ok else "FAIL"


def check(name: str, fn, results: list[dict]):
    t0 = time.perf_counter()
    try:
        detail = fn()
        results.append({"check": name, "ok": True, "detail": detail, "ms": round((time.perf_counter() - t0) * 1000, 1)})
        return detail
    except Exception as e:
        results.append({"check": name, "ok": False, "detail": f"{type(e).__name__}: {e}"[:300],
                        "ms": round((time.perf_counter() - t0) * 1000, 1)})
        return None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="results/deployment-validation")
    ap.add_argument("--seed-scale", type=float, default=0.1)
    ap.add_argument("--keep", action="store_true", help="keep the validation tenant data")
    a = ap.parse_args()

    from graphrag_platform.config import get_settings
    from graphrag_platform.datagen import generate_finance
    from graphrag_platform.db import Graph
    from graphrag_platform.embeddings import get_embedder
    from graphrag_platform.ingestion.writer import write_dataset
    from graphrag_platform.migrate import migrate
    from graphrag_platform.retrieval import Text2CypherRetriever

    s = get_settings()
    uri = os.environ.get("NEO4J_URI", s.neo4j_uri)
    results: list[dict] = []
    g = Graph(s)
    tenant = "aura-validation"
    check("connectivity", lambda: g.verify() or "connected", results)
    tls_ok, tls_detail = tls_status(uri)
    results.append({"check": "TLS encryption", "ok": tls_ok, "detail": tls_detail, "ms": 0.0})
    info = check("version / edition", lambda: g.read(
        "CALL dbms.components() YIELD name, versions, edition RETURN name, versions[0] AS version, edition")[0],
        results)
    check("APOC Core available", lambda: g.read("RETURN apoc.version() AS v")[0]["v"], results)
    check("migrations", lambda: migrate(g) or "already applied", results)
    check("indexes online", lambda: _indexes_online(g), results)

    def seed():
        g.write("MATCH (n {tenant_id: $t}) DETACH DELETE n", t=tenant)
        ds = generate_finance(scale=a.seed_scale, tenant_id=tenant)
        r = write_dataset(g, ds, get_embedder(s.embed_provider, s.embed_dim))
        g.write("CALL db.awaitIndexes(300)")
        return {"run_id": r["run_id"], "questions": len(ds.questions)}, ds

    seeded = check("write round trip (seed isolated tenant)", lambda: seed()[0], results)
    if seeded:
        ds = generate_finance(scale=a.seed_scale, tenant_id=tenant)
        t2c = Text2CypherRetriever(g, "finance")

        def accuracy():
            ok = sum(sorted(t2c.retrieve(q.question, tenant, q.target_label).ids(q.target_label)) == q.gold
                     for q in ds.questions)
            return f"{ok}/{len(ds.questions)} exact"

        check("Text2Cypher templates on target database", accuracy, results)

        def latency():
            lat = []
            for q in ds.questions[:20]:
                t0 = time.perf_counter()
                t2c.retrieve(q.question, tenant, q.target_label)
                lat.append((time.perf_counter() - t0) * 1000)
            return {"p50_ms": round(statistics.median(lat), 1), "max_ms": round(max(lat), 1)}

        check("query latency (client → database round trip)", latency, results)
        if not a.keep:
            check("cleanup", lambda: g.write("MATCH (n {tenant_id: $t}) DETACH DELETE n", t=tenant) and "done"
                  or "done", results)
    g.close()

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    target = "auradb" if "databases.neo4j.io" in uri else "neo4j"
    report = {"target": target, "uri_host": uri.split("@")[-1].split("://")[-1].split(":")[0],
              "generated_at": datetime.now(UTC).isoformat(), "server": info, "checks": results,
              "passed": all(r["ok"] is not False for r in results if r["check"] != "APOC Core available")}
    (out / f"{target}-validation.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    title = "AuraDB" if target == "auradb" else f"Neo4j {(info or {}).get('edition', 'unknown edition')}, single instance"
    lines = [f"# Deployment validation: {title}", "", f"Generated {report['generated_at']} · server "
             f"{info}", "", "| Check | Result | Detail | ms |", "|---|---|---|---|"]
    lines += [f"| {r['check']} | {label(r['ok'])} | {str(r['detail'])[:120]} | {r['ms']} |"
              for r in results]
    (out / f"{target}-validation.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0 if report["passed"] else 1


def _indexes_online(g) -> str:
    rows = g.read("SHOW INDEXES YIELD name, state RETURN name, state")
    bad = [r["name"] for r in rows if r["state"] != "ONLINE"]
    if bad:
        raise RuntimeError(f"not online: {bad}")
    return f"{len(rows)} online"


if __name__ == "__main__":
    raise SystemExit(main())
