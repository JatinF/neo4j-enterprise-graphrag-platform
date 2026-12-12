"""Graph scalability and concurrency benchmark.

For each scale factor the synthetic graphs are generated into dedicated tenants, ingested (timed),
and a fixed query mix is measured: template Text2Cypher per intent, graph expansion and vector search.
Concurrency: the router query mix is run from N threads for a fixed duration; throughput and latency
percentiles are reported.
"""

from __future__ import annotations

import multiprocessing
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
                   concurrency: list[int] = (1, 4, 16, 32), duration_s: float = 15.0,
                   processes: list[int] = ()) -> dict:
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
            conc += [run_process_level(p, level, scale, duration_s) for p in processes for level in concurrency
                     if level >= p]
        for ds in dss:
            _wipe(graph, ds.tenant_id)
    return {"latency": rows, "concurrency": conc}


def run_concurrency(graph: Graph, embedder: Embedder, dss, levels, duration_s: float) -> list[dict]:
    work = [(ds, q) for ds in dss for q in ds.questions]
    routers = {ds.domain: RouterRetriever(graph, embedder, ds.domain) for ds in dss}
    rows = []
    for n in levels:
        with PoolSampler(graph) as pool:
            started = time.time()
            row = _run_level(n, work, routers, duration_s)
        rows.append(row | {"pool_peak_in_use": pool.peak, "pool_mean_in_use": pool.mean,
                           "started": started, "ended": time.time()})
    return rows


def connections_in_use(driver) -> int | None:
    """Connections the driver has checked out. Reads driver internals, so None if they change."""
    try:
        return sum(c.in_use for conns in list(driver._pool.connections.values()) for c in list(conns))
    except AttributeError:
        return None


class PoolSampler:
    """Sample connection-pool use every 100 ms for the duration of a with-block."""

    def __init__(self, graph: Graph):
        self.graph, self.samples, self.stop = graph, [], threading.Event()
        self.thread = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        while not self.stop.wait(0.1):
            n = connections_in_use(self.graph.driver)
            if n is not None:
                self.samples.append(n)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self.stop.set()
        self.thread.join()

    @property
    def peak(self) -> int | None:
        return max(self.samples, default=None)

    @property
    def mean(self) -> float | None:
        return round(statistics.fmean(self.samples), 1) if self.samples else None


def _load(n: int, work: list, routers: dict, duration_s: float, seed: int = 0) -> tuple[list[float], int]:
    """Run the query mix from n threads for duration_s; return latencies (ms) and the error count."""
    lat: list[float] = []
    errors = [0]
    lock = threading.Lock()
    stop = time.perf_counter() + duration_s

    def worker(i: int) -> None:
        rng = random.Random(seed + i)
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

    with ThreadPoolExecutor(max_workers=n) as ex:
        list(ex.map(worker, range(n)))
    return lat, errors[0]


def _row(processes: int, threads: int, lat: list[float], errors: int, elapsed: float) -> dict:
    return {"processes": processes, "threads": threads, "requests": len(lat), "errors": errors,
            "qps": round(len(lat) / elapsed, 1), "p50_ms": round(percentile(lat, 50), 1),
            "p95_ms": round(percentile(lat, 95), 1), "p99_ms": round(percentile(lat, 99), 1)}


def _run_level(n: int, work: list, routers: dict, duration_s: float) -> dict:
    t0 = time.perf_counter()
    lat, errors = _load(n, work, routers, duration_s)
    return _row(1, n, lat, errors, time.perf_counter() - t0)


def _process_worker(args: tuple) -> tuple[list[float], int, float]:
    """One load-generating process with its own driver, so client-side Python is not serialised."""
    scale, threads, duration_s, seed = args
    from ..config import get_settings
    from ..embeddings import get_embedder

    tag = str(scale).replace(".", "_")
    dss = [generate_healthcare(scale=scale, tenant_id=f"hc-scale-{tag}"),
           generate_finance(scale=scale, tenant_id=f"fin-scale-{tag}")]
    settings = get_settings()
    graph = Graph(settings)
    embedder = get_embedder(settings.embed_provider, settings.embed_dim)
    routers = {ds.domain: RouterRetriever(graph, embedder, ds.domain) for ds in dss}
    work = [(ds, q) for ds in dss for q in ds.questions]
    try:
        t0 = time.perf_counter()
        lat, errors = _load(threads, work, routers, duration_s, seed)
        return lat, errors, time.perf_counter() - t0
    finally:
        graph.close()


def run_process_level(processes: int, threads: int, scale: float, duration_s: float) -> dict:
    """threads in total, split across processes."""
    each = max(1, threads // processes)
    with multiprocessing.get_context("spawn").Pool(processes) as pool:
        parts = pool.map(_process_worker, [(scale, each, duration_s, 1000 * p) for p in range(processes)])
    lat = [x for part in parts for x in part[0]]
    return _row(processes, each * processes, lat, sum(p[1] for p in parts), max(p[2] for p in parts))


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
         f"{meta.get('runner', 'single host')} (client and database share the host)", "",
         "| Client processes | Threads in total | Requests | Errors | QPS | p50 ms | p95 ms | p99 ms |",
         "|---|---|---|---|---|---|---|---|"]
    for c in r["concurrency"]:
        L.append(f"| {c.get('processes', 1)} | {c['threads']} | {c['requests']} | {c['errors']} | {c['qps']} | {c['p50_ms']} | "
                 f"{c['p95_ms']} | {c['p99_ms']} |")
    return "\n".join(L) + "\n"
