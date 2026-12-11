"""Graph scalability and concurrency benchmark.

For each scale factor the synthetic graphs are generated into dedicated tenants, ingested (timed),
and a fixed query mix is measured: template Text2Cypher per intent, graph expansion and vector search.
Concurrency: the router query mix is run from N threads for a fixed duration; throughput and latency
percentiles are reported.
"""

from __future__ import annotations

import random
import statistics
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from ..datagen import generate_finance, generate_healthcare
from ..db import Graph
from ..embeddings import Embedder
from ..ingestion.writer import write_dataset
from ..retrieval import GraphExpandRetriever, RouterRetriever, Text2CypherRetriever, VectorRetriever
from .metrics import percentile


def _wipe(graph: Graph, tenant: str) -> None:
    graph.autocommit("MATCH (n {tenant_id: $t}) CALL { WITH n DETACH DELETE n } IN TRANSACTIONS OF 5000 ROWS",
                     t=tenant)


def _time_retrieve(retriever, q, tenant: str, reps: int) -> list[float]:
    out = []
    for _ in range(reps):
        t0 = time.perf_counter()
        retriever.retrieve(q.question, tenant, q.target_label)
        out.append((time.perf_counter() - t0) * 1000)
    return out


def run_scale_eval(graph: Graph, embedder: Embedder, scales: list[float], reps: int = 5,
                   concurrency: list[int] = (1, 4, 16, 32), duration_s: float = 15.0) -> dict:
    rows, conc = [], []
    for scale in scales:
        tag = str(scale).replace(".", "_")
        dss = [generate_healthcare(scale=scale, tenant_id=f"hc-scale-{tag}"),
               generate_finance(scale=scale, tenant_id=f"fin-scale-{tag}")]
        for ds in dss:
            _wipe(graph, ds.tenant_id)
        t0 = time.perf_counter()
        for ds in dss:
            write_dataset(graph, ds, embedder)
        ingest_s = time.perf_counter() - t0
        size = graph.read("MATCH (n) WHERE n.tenant_id IN $t WITH count(n) AS nodes "
                          "MATCH (a)-[r]->() WHERE a.tenant_id IN $t RETURN nodes, count(r) AS rels",
                          t=[d.tenant_id for d in dss])[0]
        lat: dict[str, list[float]] = {}
        for ds in dss:
            by_intent = {}
            for q in ds.questions:
                by_intent.setdefault(q.intent, q)
            t2c = Text2CypherRetriever(graph, ds.domain)
            gx = GraphExpandRetriever(graph, embedder, ds.domain)
            vec = VectorRetriever(graph, embedder)
            for intent, q in by_intent.items():
                lat[f"text2cypher:{intent}"] = _time_retrieve(t2c, q, ds.tenant_id, reps)
            q = ds.questions[0]
            lat[f"graph_expand:{ds.domain}"] = _time_retrieve(gx, q, ds.tenant_id, reps)
            lat[f"vector:{ds.domain}"] = _time_retrieve(vec, q, ds.tenant_id, reps)
        for k, v in lat.items():
            rows.append({"scale": scale, "nodes": size["nodes"], "rels": size["rels"], "ingest_s": round(ingest_s, 1),
                         "query": k, "p50_ms": round(statistics.median(v), 1),
                         "p95_ms": round(percentile(v, 95), 1)})
        if scale == max(scales):
            conc = run_concurrency(graph, embedder, dss, concurrency, duration_s)
        for ds in dss:
            _wipe(graph, ds.tenant_id)
    return {"latency": rows, "concurrency": conc}


def run_concurrency(graph: Graph, embedder: Embedder, dss, levels, duration_s: float) -> list[dict]:
    work = [(ds, q) for ds in dss for q in ds.questions]
    routers = {ds.domain: RouterRetriever(graph, embedder, ds.domain) for ds in dss}
    return [_run_level(n, work, routers, duration_s) for n in levels]


def _run_level(n: int, work: list, routers: dict, duration_s: float) -> dict:
    lat: list[float] = []
    errors = [0]
    lock = threading.Lock()
    stop = time.perf_counter() + duration_s

    def worker(seed: int) -> None:
        rng = random.Random(seed)
        while time.perf_counter() < stop:
            ds, q = rng.choice(work)
            t0 = time.perf_counter()
            try:
                routers[ds.domain].retrieve(q.question, ds.tenant_id, q.target_label)
                ms = (time.perf_counter() - t0) * 1000
                with lock:
                    lat.append(ms)
            except Exception:
                with lock:
                    errors[0] += 1

    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=n) as ex:
        list(ex.map(worker, range(n)))
    elapsed = time.perf_counter() - t0
    return {"threads": n, "requests": len(lat), "errors": errors[0], "qps": round(len(lat) / elapsed, 1),
            "p50_ms": round(percentile(lat, 50), 1), "p95_ms": round(percentile(lat, 95), 1),
            "p99_ms": round(percentile(lat, 99), 1)}


def render_scale_markdown(r: dict, meta: dict) -> str:
    L = ["# Graph scalability", "", f"Neo4j {meta.get('neo4j_version', '?')} · runner `{meta.get('runner')}` · "
         f"{meta.get('reps')} repetitions per query", "",
         "| Scale | Nodes | Relationships | Ingest s | Query | p50 ms | p95 ms |", "|---|---|---|---|---|---|---|"]
    for x in r["latency"]:
        L.append(f"| {x['scale']} | {x['nodes']:,} | {x['rels']:,} | {x['ingest_s']} | {x['query']} | "
                 f"{x['p50_ms']} | {x['p95_ms']} |")
    return "\n".join(L) + "\n"


def render_concurrency_markdown(r: dict, meta: dict) -> str:
    L = ["# Concurrency", "", f"Router query mix (Text2Cypher templates with fallbacks) on the largest scale · "
         f"{meta.get('duration_s')} s per level · Neo4j {meta.get('neo4j_version', '?')} · "
         "single GitHub-hosted runner (client and database share 4 vCPU)", "",
         "| Threads | Requests | Errors | QPS | p50 ms | p95 ms | p99 ms |", "|---|---|---|---|---|---|---|"]
    for c in r["concurrency"]:
        L.append(f"| {c['threads']} | {c['requests']} | {c['errors']} | {c['qps']} | {c['p50_ms']} | "
                 f"{c['p95_ms']} | {c['p99_ms']} |")
    return "\n".join(L) + "\n"
