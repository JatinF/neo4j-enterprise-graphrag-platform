"""Apply Debezium PostgreSQL change events to Neo4j.

Writes are idempotent and ordered by log sequence number, so at-least-once delivery and replays are safe.
Deleted rows leave a tombstoned node (``deleted = true``) so an older event cannot resurrect them.
"""

from __future__ import annotations

LABELS = {"customers": "CrmCustomer", "organizations": "CrmOrganization"}

CONSTRAINTS = [
    f"CREATE CONSTRAINT {label.lower()}_identity IF NOT EXISTS FOR (n:{label}) "
    "REQUIRE (n.tenant_id, n.id) IS UNIQUE"
    for label in LABELS.values()
]

_A = "(a:CrmCustomer {tenant_id: $tenant, id: $customer})"
_B = "(b:CrmOrganization {tenant_id: $tenant, id: $org})"


def to_operation(table: str, event: dict, tenant: str) -> tuple[str, dict]:
    """Translate one Debezium event value (op c/r/u/d) into a Cypher statement and parameters."""
    op = event["op"]
    row = event["before"] if op == "d" else event["after"]
    params: dict = {"tenant": tenant, "lsn": int(event["source"]["lsn"])}
    if table in LABELS:
        node = (f"MERGE (n:{LABELS[table]} {{tenant_id: $tenant, id: $id}}) "
                "WITH n WHERE coalesce(n.source_lsn, -1) <= $lsn ")
        params["id"] = row["id"]
        if op == "d":
            return (node + "SET n.deleted = true, n.source_lsn = $lsn "
                    "WITH n OPTIONAL MATCH (n)-[r:OWNS]-() DELETE r"), params
        params["props"] = {k: v for k, v in row.items() if k != "id"}
        return node + "SET n += $props, n.deleted = false, n.source_lsn = $lsn", params
    if table == "ownership":
        params |= {"customer": row["customer_id"], "org": row["organization_id"]}
        if op == "d":
            return f"MATCH {_A}-[r:OWNS]->{_B} WHERE coalesce(r.source_lsn, -1) <= $lsn DELETE r", params
        params["pct"] = float(row["pct"])
        return (f"MERGE {_A} MERGE {_B} WITH a, b "
                "WHERE NOT coalesce(a.deleted, false) AND NOT coalesce(b.deleted, false) "
                "MERGE (a)-[r:OWNS]->(b) WITH r WHERE coalesce(r.source_lsn, -1) <= $lsn "
                "SET r.pct = $pct, r.source_lsn = $lsn"), params
    raise ValueError(f"unmapped table: {table}")
