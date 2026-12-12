"""Failover and quorum tests against the three-primary cluster in cluster-compose.yml."""

from __future__ import annotations

import subprocess
import sys
import threading
import time
from pathlib import Path

from neo4j import GraphDatabase, Query
from report import Report, wait_for

from graphrag_platform.config import get_settings
from graphrag_platform.datagen import generate_finance
from graphrag_platform.db import Graph
from graphrag_platform.embeddings import get_embedder
from graphrag_platform.ingestion.writer import write_dataset
from graphrag_platform.migrate import migrate

COMPOSE = ["docker", "compose", "-f", str(Path(__file__).with_name("cluster-compose.yml"))]
PORTS = {"server1": 7681, "server2": 7682, "server3": 7683}


def compose(*args: str) -> None:
    subprocess.run([*COMPOSE, *args], check=True)


def driver(retry_s: float = 90):
    return GraphDatabase.driver(
        "neo4j://cluster:7687", auth=("neo4j", "ci-password"), connection_timeout=5,
        max_transaction_retry_time=retry_s, resolver=lambda _: [("localhost", p) for p in PORTS.values()])


def healthy_servers(d) -> bool:
    rows, _, _ = d.execute_query("SHOW SERVERS YIELD state, health", database_="system")
    return len([r for r in rows if r["state"] == "Enabled" and r["health"] == "Available"]) == 3


def members(d) -> list[dict]:
    rows, _, _ = d.execute_query(
        "SHOW DATABASE neo4j YIELD address, role, writer, currentStatus", database_="system")
    return [r.data() for r in rows]


def all_online(d) -> bool:
    m = members(d)
    return (healthy_servers(d) and len(m) == 3 and all(r["currentStatus"] == "online" for r in m)
            and sum(r["writer"] for r in m) == 1)


def writer(d) -> str:
    address = next(r["address"] for r in members(d) if r["writer"])
    return next(name for name, port in PORTS.items() if address.endswith(str(port)))


def write(d, seq: int) -> None:
    d.execute_query("MERGE (:FailoverProbe {seq: $seq})", seq=seq, database_="neo4j")


def stored(d) -> set[int]:
    rows, _, _ = d.execute_query("MATCH (p:FailoverProbe) RETURN p.seq AS s", database_="neo4j")
    return {r["s"] for r in rows}


def main() -> int:
    rep = Report("cluster-failover", "Neo4j Enterprise cluster failover",
                 "Three primaries in Docker containers on one CI runner (evaluation licence). "
                 "Not a multi-host or multi-zone deployment; no TLS.")
    d = driver()
    try:
        wait_for(lambda: all_online(d), 420, what="three-primary cluster")
        rep.check("cluster formed", True, "3 servers enabled, database neo4j online on 3 members, 1 writer")

        s = get_settings()
        g = Graph(s, driver=d)
        migrate(g)
        ds = generate_finance(scale=0.2)
        write_dataset(g, ds, get_embedder(s.embed_provider, s.embed_dim))
        rep.check("platform migrations and seed on cluster", True, f"{len(ds.entities)} entities written")

        acked: list[int] = []
        for seq in range(50):
            write(d, seq)
            acked.append(seq)
        old = writer(d)
        t0 = time.monotonic()
        compose("kill", old)
        write(d, 50)
        recovery = time.monotonic() - t0
        acked.append(50)
        for seq in range(51, 100):
            write(d, seq)
            acked.append(seq)
        wait_for(lambda: writer(d) != old, 60, what="new writer")
        new = writer(d)
        lost = set(acked) - stored(d)
        rep.check("writer failover", new != old, f"killed {old}; {new} became writer")
        rep.check("no acknowledged write lost", not lost, f"{len(acked)} acknowledged, {len(lost)} missing")
        rep.metrics["writer kill to next acknowledged write (s)"] = round(recovery, 1)

        compose("start", old)
        wait_for(lambda: all_online(d), 300, what="rejoin")
        rep.check("killed server rejoins", True, f"{old} online again")

        current = writer(d)
        down = [next(n for n in PORTS if n != current), current]
        compose("kill", *down)
        outcome: list[str] = []

        def attempt() -> None:
            q = driver(retry_s=10)
            try:
                with q.session(database="neo4j") as session:
                    session.run(Query("CREATE (:FailoverProbe {seq: -1})", timeout=10)).consume()
                outcome.append("acknowledged")
            except Exception as e:
                outcome.append(type(e).__name__)
            finally:
                q.close()

        t = threading.Thread(target=attempt, daemon=True)
        t.start()
        t.join(45)
        result = outcome[0] if outcome else "no acknowledgement within 45s"
        rep.check("writes refused without quorum", result != "acknowledged", f"2 of 3 servers down: {result}")

        compose("start", *down)
        wait_for(lambda: all_online(d), 420, what="quorum restored")
        write(d, 100)
        lost = set(acked + [100]) - stored(d)
        rep.check("writes resume after quorum restored", not lost, f"{len(lost)} acknowledged writes missing")
    except Exception as e:
        rep.check("test run completed", False, f"{type(e).__name__}: {e}"[:300])
    finally:
        rep.write()
        d.close()
    return 0 if rep.passed else 1


if __name__ == "__main__":
    sys.exit(main())
