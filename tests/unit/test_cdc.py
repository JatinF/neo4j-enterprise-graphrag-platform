import pytest

from graphrag_platform.cdc import to_operation


def event(op, row, lsn=10):
    return {"op": op, "before": row if op == "d" else None, "after": None if op == "d" else row,
            "source": {"lsn": lsn}}


def test_node_upsert_is_lsn_guarded():
    cypher, p = to_operation("customers", event("u", {"id": "c1", "name": "A"}), "t")
    assert "source_lsn, -1) <= $lsn" in cypher and p["props"] == {"name": "A"} and p["lsn"] == 10


def test_node_delete_tombstones_and_removes_relationships():
    cypher, _ = to_operation("organizations", event("d", {"id": "o1"}), "t")
    assert "n.deleted = true" in cypher and "DELETE r" in cypher


def test_relationship_events():
    row = {"customer_id": "c1", "organization_id": "o1", "pct": 40}
    assert "MERGE (a)-[r:OWNS]->(b)" in to_operation("ownership", event("c", row), "t")[0]
    assert to_operation("ownership", event("d", row), "t")[0].startswith("MATCH")


def test_unknown_table_rejected():
    with pytest.raises(ValueError):
        to_operation("secrets", event("c", {"id": 1}), "t")
