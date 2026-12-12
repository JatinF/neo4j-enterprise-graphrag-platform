"""Apply Debezium PostgreSQL change events to Neo4j.

Writes are idempotent and ordered by log sequence number, so at-least-once delivery and replays are safe.
Deleted rows leave a tombstoned node (``deleted = true``) so an older event cannot resurrect them.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator

LABELS = {"customers": "CrmCustomer", "organizations": "CrmOrganization"}

CONSTRAINTS = [
    f"CREATE CONSTRAINT {label.lower()}_identity IF NOT EXISTS FOR (n:{label}) "
    "REQUIRE (n.tenant_id, n.id) IS UNIQUE"
    for label in LABELS.values()
]

_A = "(a:CrmCustomer {tenant_id: $tenant, id: row.customer})"
_B = "(b:CrmOrganization {tenant_id: $tenant, id: row.org})"
_EACH = "UNWIND $rows AS row "


def to_operation(table: str, event: dict, tenant: str) -> tuple[str, dict]:
    """Translate one Debezium event value (op c/r/u/d) into a Cypher statement and parameters.

    Statements read their values from ``$rows``, so consecutive events with the same statement
    can share one transaction (see ``to_batches``).
    """
    op = event["op"]
    record = event["before"] if op == "d" else event["after"]
    row: dict = {"lsn": int(event["source"]["lsn"])}
    if table in LABELS:
        node = (f"{_EACH}MERGE (n:{LABELS[table]} {{tenant_id: $tenant, id: row.id}}) "
                "WITH n, row WHERE coalesce(n.source_lsn, -1) <= row.lsn ")
        row["id"] = record["id"]
        if op == "d":
            cypher = (node + "SET n.deleted = true, n.source_lsn = row.lsn "
                      "WITH n OPTIONAL MATCH (n)-[r:OWNS]-() DELETE r")
        else:
            row["props"] = {k: v for k, v in record.items() if k != "id"}
            cypher = node + "SET n += row.props, n.deleted = false, n.source_lsn = row.lsn"
    elif table == "ownership":
        row |= {"customer": record["customer_id"], "org": record["organization_id"]}
        if op == "d":
            cypher = f"{_EACH}MATCH {_A}-[r:OWNS]->{_B} WHERE coalesce(r.source_lsn, -1) <= row.lsn DELETE r"
        else:
            row["pct"] = float(record["pct"])
            cypher = (f"{_EACH}MERGE {_A} MERGE {_B} WITH a, b, row "
                      "WHERE NOT coalesce(a.deleted, false) AND NOT coalesce(b.deleted, false) "
                      "MERGE (a)-[r:OWNS]->(b) WITH r, row WHERE coalesce(r.source_lsn, -1) <= row.lsn "
                      "SET r.pct = row.pct, r.source_lsn = row.lsn")
    else:
        raise ValueError(f"unmapped table: {table}")
    return cypher, {"tenant": tenant, "rows": [row]}


def to_batches(events: Iterable[tuple[str, dict]], tenant: str, max_rows: int = 2000) -> Iterator[tuple[str, dict]]:
    """Group consecutive (table, event) pairs that share a statement. Source order is preserved."""
    cypher, params = None, None
    for table, event in events:
        next_cypher, next_params = to_operation(table, event, tenant)
        if next_cypher == cypher and len(params["rows"]) < max_rows:
            params["rows"] += next_params["rows"]
            continue
        if cypher:
            yield cypher, params
        cypher, params = next_cypher, next_params
    if cypher:
        yield cypher, params
