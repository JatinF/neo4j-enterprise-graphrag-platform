"""Online backup, total loss of the server and its data, restore to a new server, and verification."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

from neo4j import GraphDatabase
from report import Report, wait_for

from graphrag_platform.config import get_settings
from graphrag_platform.datagen import generate_finance, generate_healthcare
from graphrag_platform.db import Graph
from graphrag_platform.embeddings import get_embedder
from graphrag_platform.ingestion.writer import write_dataset
from graphrag_platform.migrate import migrate

BACKUPS = Path("backups").resolve()


def docker(*args: str) -> str:
    return subprocess.run(["docker", *args], check=True, capture_output=True, text=True).stdout


def start(name: str) -> None:
    docker("run", "-d", "--name", name, "-p", "7687:7687", "-v", f"{BACKUPS}:/backups",
           "-e", "NEO4J_AUTH=neo4j/ci-password", "-e", "NEO4J_ACCEPT_LICENSE_AGREEMENT=eval",
           "neo4j:5-enterprise")


def connect():
    d = GraphDatabase.driver("neo4j://localhost:7687", auth=("neo4j", "ci-password"))
    wait_for(lambda: d.verify_connectivity() or True, 240, what="Neo4j")
    return d


def rows(d, cypher: str, database: str = "neo4j") -> list[dict]:
    records, _, _ = d.execute_query(cypher, database_=database)
    return [r.data() for r in records]


def fingerprint(d) -> dict:
    """Counts plus a content hash over every node and relationship (independent of internal ids)."""
    nodes = sorted(json.dumps([sorted(r["l"]), r["p"]], sort_keys=True, default=str)
                   for r in rows(d, "MATCH (n) RETURN labels(n) AS l, properties(n) AS p"))
    rels = sorted(json.dumps([r["a"], r["t"], r["b"], r["p"]], sort_keys=True, default=str) for r in rows(
        d, "MATCH (a)-[r]->(b) RETURN properties(a) AS a, type(r) AS t, properties(b).id AS b, "
           "properties(r) AS p"))
    return {"nodes": len(nodes), "relationships": len(rels),
            "indexes_online": len(rows(d, "SHOW INDEXES YIELD state WHERE state = 'ONLINE' RETURN state")),
            "constraints": len(rows(d, "SHOW CONSTRAINTS YIELD name RETURN name")),
            "sha256": hashlib.sha256("\n".join(nodes + rels).encode()).hexdigest()}


def main() -> int:
    rep = Report("backup-restore", "Backup, restore and disaster recovery",
                 "Single Neo4j 5 Enterprise container on a CI runner (evaluation licence). The server and its "
                 "data volume are destroyed; the backup survives on the runner disk. Users and roles "
                 "(system database) are not part of this test.")
    BACKUPS.mkdir(exist_ok=True)
    BACKUPS.chmod(0o777)
    try:
        start("source")
        d = connect()
        s = get_settings()
        g = Graph(s, driver=d)
        migrate(g)
        embedder = get_embedder(s.embed_provider, s.embed_dim)
        for ds in (generate_healthcare(scale=0.5), generate_finance(scale=0.5)):
            write_dataset(g, ds, embedder)
        rows(d, "CALL db.awaitIndexes(300)")
        before = fingerprint(d)

        t0 = time.monotonic()
        docker("exec", "source", "neo4j-admin", "database", "backup", "--to-path=/backups", "neo4j")
        rep.metrics["online backup duration (s)"] = round(time.monotonic() - t0, 1)
        files = sorted(docker("exec", "source", "sh", "-c", "ls /backups/*.backup").split())
        rep.check("online backup", bool(files), Path(files[-1]).name if files else "no artifact")

        rows(d, "UNWIND range(1, 25) AS i CREATE (:AfterBackup {i: i})")
        d.close()

        t0 = time.monotonic()
        docker("rm", "-f", "-v", "source")
        start("replacement")
        d = connect()
        rows(d, "STOP DATABASE neo4j WAIT", "system")
        docker("exec", "-u", "neo4j", "replacement", "neo4j-admin", "database", "restore",
               f"--from-path={files[-1]}", "--overwrite-destination=true", "neo4j")
        rows(d, "START DATABASE neo4j WAIT", "system")
        wait_for(lambda: rows(d, "CALL db.awaitIndexes(300)") is not None, 300, what="restored database")
        after = fingerprint(d)
        rto = time.monotonic() - t0

        for key in ("nodes", "relationships", "indexes_online", "constraints"):
            rep.check(f"restored {key}", before[key] == after[key], f"before {before[key]}, after {after[key]}")
        rep.check("content hash identical", before["sha256"] == after["sha256"], after["sha256"][:16])
        lost = 25 - rows(d, "MATCH (n:AfterBackup) RETURN count(n) AS c")[0]["c"]
        rep.check("data loss limited to writes after the backup", lost == 25,
                  f"{lost} of 25 post-backup writes absent")
        rep.metrics["recovery time: server destroyed to verified restore (s)"] = round(rto, 1)
        rep.metrics["recovery point"] = "last backup (writes after it are lost)"
        d.close()
    except subprocess.CalledProcessError as e:
        rep.check("test run completed", False, (e.stderr or str(e)).strip().replace("\n", " ")[-300:])
    except Exception as e:
        rep.check("test run completed", False, f"{type(e).__name__}: {e}"[:300])
    finally:
        rep.write()
    return 0 if rep.passed else 1


if __name__ == "__main__":
    sys.exit(main())
