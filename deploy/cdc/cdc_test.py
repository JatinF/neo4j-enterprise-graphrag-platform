"""End-to-end CDC: initial migration, live changes, consumer restart and replay, with reconciliation."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import uuid
from pathlib import Path

import httpx
from kafka import KafkaConsumer
from neo4j import GraphDatabase

sys.path.insert(0, str(Path(__file__).parents[1] / "resilience"))
from report import Report, wait_for  # noqa: E402

from graphrag_platform.cdc import CONSTRAINTS, to_batches  # noqa: E402

HERE = Path(__file__).parent
TENANT = "cdc-demo"
TOPICS = [f"crm.public.{t}" for t in ("customers", "organizations", "ownership")]
CUSTOMERS = int(os.environ.get("CDC_CUSTOMERS", "1000"))
ORGS, LINKS = CUSTOMERS // 5, CUSTOMERS * 3 // 2
WAIT_S = 240 + CUSTOMERS // 200  # larger sources need longer before the test gives up

SCHEMA = f"""
CREATE TABLE customers (id text PRIMARY KEY, name text NOT NULL, segment text NOT NULL);
CREATE TABLE organizations (id text PRIMARY KEY, name text NOT NULL, country text NOT NULL);
CREATE TABLE ownership (customer_id text REFERENCES customers ON DELETE CASCADE,
  organization_id text REFERENCES organizations ON DELETE CASCADE, pct double precision NOT NULL,
  PRIMARY KEY (customer_id, organization_id));
INSERT INTO customers SELECT 'c'||i, 'Customer '||i, (ARRAY['retail','sme','corporate'])[1 + i % 3]
  FROM generate_series(1, {CUSTOMERS}) i;
INSERT INTO organizations SELECT 'o'||i, 'Org '||i, (ARRAY['US','UK','SG'])[1 + i % 3]
  FROM generate_series(1, {ORGS}) i;
INSERT INTO ownership SELECT 'c'||(1 + i % {CUSTOMERS}), 'o'||(1 + (i * 7) % {ORGS}), 1 + i % 99
  FROM generate_series(0, {LINKS - 1}) i ON CONFLICT DO NOTHING;
"""

CHANGES = {
    "insert": "INSERT INTO customers VALUES ('c-new','New','sme');"
              "INSERT INTO ownership VALUES ('c-new','o1',55);",
    "update": "UPDATE customers SET segment='corporate' WHERE id='c1';"
              "UPDATE ownership SET pct=99 WHERE customer_id='c-new';",
    "delete": "DELETE FROM customers WHERE id='c2'; DELETE FROM ownership WHERE customer_id='c3';",
}

WHILE_STOPPED = ("INSERT INTO organizations VALUES ('o-late','Late Org','US');"
                 "UPDATE customers SET name='Renamed' WHERE id='c4';"
                 "INSERT INTO ownership VALUES ('c4','o-late',10);"
                 "DELETE FROM organizations WHERE id='o2';")


def psql(sql: str) -> str:
    cmd = ["docker", "compose", "-f", str(HERE / "docker-compose.yml"), "exec", "-T", "postgres",
           "psql", "-U", "postgres", "-d", "crm", "-v", "ON_ERROR_STOP=1", "-At", "-F", "|"]
    return subprocess.run(cmd, input=sql, check=True, capture_output=True, text=True).stdout


def source_state() -> dict:
    def q(sql):
        return sorted(tuple(line.split("|")) for line in psql(sql).splitlines() if line)

    links = q("SELECT customer_id, organization_id, pct FROM ownership")
    return {"customers": q("SELECT id, name, segment FROM customers"),
            "organizations": q("SELECT id, name, country FROM organizations"),
            "ownership": [(a, b, float(p)) for a, b, p in links]}


def graph_state(d) -> dict:
    def q(cypher):
        records, _, _ = d.execute_query(cypher, t=TENANT)
        return sorted(tuple(r.values()) for r in records)

    node = "MATCH (n:{} {{tenant_id: $t}}) WHERE n.deleted = false RETURN n.id, n.name, n.{}"
    return {"customers": q(node.format("CrmCustomer", "segment")),
            "organizations": q(node.format("CrmOrganization", "country")),
            "ownership": q("MATCH (a:CrmCustomer {tenant_id: $t})-[r:OWNS]->(b) RETURN a.id, b.id, r.pct")}


def consumer(group: str) -> KafkaConsumer:
    return KafkaConsumer(*TOPICS, bootstrap_servers="localhost:29092", group_id=group,
                         auto_offset_reset="earliest", enable_auto_commit=False, max_poll_records=5000)


def apply(d, batch: dict) -> int:
    events = [(tp.topic.rsplit(".", 1)[1], json.loads(m.value))
              for tp, messages in batch.items() for m in messages if m.value is not None]
    for cypher, params in to_batches(events, TENANT):
        d.execute_query(cypher, **params)
    return len(events)


def apply_until(c: KafkaConsumer, d, expected: dict, timeout: float = WAIT_S) -> tuple[bool, int, float]:
    """Apply events until the topics go quiet and the graph equals the source. Commit after each batch."""
    t0, applied, done_at, quiet = time.monotonic(), 0, 0.0, 0
    while time.monotonic() - t0 < timeout:
        batch = c.poll(timeout_ms=1000)
        if batch:
            applied += apply(d, batch)
            c.commit()
            done_at, quiet = time.monotonic() - t0, 0
            continue
        quiet += 1
        if applied and quiet >= 3 and graph_state(d) == expected:
            return True, applied, done_at
    return False, applied, done_at


def counts(state: dict) -> str:
    return ", ".join(f"{len(v)} {k}" for k, v in state.items())


def main() -> int:
    rep = Report(os.environ.get("CDC_REPORT", "cdc"), "PostgreSQL to Neo4j migration and change data capture",
                 "PostgreSQL 16, Debezium 3.0, Kafka 3.9 (one broker) and Neo4j 5 Enterprise in containers on one "
                 f"CI runner. Synthetic CRM dataset with {CUSTOMERS:,} customers.")
    try:
        d = GraphDatabase.driver("neo4j://localhost:7687", auth=("neo4j", "ci-password"))
        wait_for(lambda: d.verify_connectivity() or True, 240, what="Neo4j")
        for stmt in CONSTRAINTS:
            d.execute_query(stmt)
        wait_for(lambda: psql("SELECT 1"), 120, what="PostgreSQL")
        psql(SCHEMA)
        json_converter = "org.apache.kafka.connect.json.JsonConverter"
        config = {
            "connector.class": "io.debezium.connector.postgresql.PostgresConnector", "plugin.name": "pgoutput",
            "database.hostname": "postgres", "database.port": "5432", "database.user": "postgres",
            "database.password": "ci-password", "database.dbname": "crm", "topic.prefix": "crm",
            "table.include.list": "public.customers,public.organizations,public.ownership",
            "snapshot.mode": "initial", "tombstones.on.delete": "false",
            "key.converter": json_converter, "key.converter.schemas.enable": "false",
            "value.converter": json_converter, "value.converter.schemas.enable": "false",
        }
        url = "http://localhost:8083/connectors"
        wait_for(lambda: httpx.get(url).status_code == 200, 240, what="Kafka Connect")
        httpx.put(f"{url}/crm/config", json=config, timeout=60).raise_for_status()

        def running():
            tasks = httpx.get(f"{url}/crm/status").json()["tasks"]
            return tasks and tasks[0]["state"] == "RUNNING"

        def topics_exist():
            probe = KafkaConsumer(bootstrap_servers="localhost:29092")
            try:
                return set(TOPICS) <= probe.topics()
            finally:
                probe.close()

        wait_for(running, 120, what="Debezium task")
        wait_for(topics_exist, WAIT_S, what="change topics")

        group = f"graph-{uuid.uuid4().hex[:8]}"
        c = consumer(group)
        expected = source_state()
        ok, n, secs = apply_until(c, d, expected)
        rep.check("initial migration reconciles row for row", ok, f"{counts(expected)}; {n} events")
        rep.metrics["initial load: events applied per second"] = round(n / secs, 1) if secs else 0

        lags = []
        for name, sql in CHANGES.items():
            psql(sql)
            expected = source_state()
            ok, n, secs = apply_until(c, d, expected)
            lags.append(secs)
            rep.check(f"live {name} reaches the graph", ok, f"{n} events; {counts(expected)}")
        rep.metrics["source commit to last event applied, worst of 3 (s)"] = round(max(lags), 1)

        c.close()
        psql(WHILE_STOPPED)
        c = consumer(group)
        expected = source_state()
        ok, n, _ = apply_until(c, d, expected)
        rep.check("consumer restart catches up from committed offsets", ok, f"{n} events after restart")
        c.close()

        replay = consumer(f"replay-{uuid.uuid4().hex[:8]}")
        ok, total, _ = apply_until(replay, d, source_state())
        replay.close()
        rep.check("full replay is idempotent", ok, f"{total} events replayed; graph matches source")
        d.close()
    except Exception as e:
        rep.check("test run completed", False, f"{type(e).__name__}: {e}"[:300])
    finally:
        rep.write()
    return 0 if rep.passed else 1


if __name__ == "__main__":
    sys.exit(main())
