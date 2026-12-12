"""Neo4j driver wrapper: managed transactions, read-only execution, EXPLAIN plans."""

from __future__ import annotations

import os
from collections.abc import Iterable
from typing import Any

from neo4j import Driver, GraphDatabase, Query, RoutingControl

from .config import Settings, get_settings


class Graph:
    def __init__(self, settings: Settings | None = None, driver: Driver | None = None):
        self.settings = settings or get_settings()
        self.driver = driver or GraphDatabase.driver(
            self.settings.neo4j_uri,
            auth=(self.settings.neo4j_user, self.settings.neo4j_password),
            max_connection_pool_size=int(os.environ.get("NEO4J_MAX_POOL", "50")),
        )
        self.database = self.settings.neo4j_database

    def close(self) -> None:
        self.driver.close()

    def verify(self) -> None:
        self.driver.verify_connectivity()

    def read(self, cypher: str, timeout: float | None = None, **params: Any) -> list[dict]:
        q = Query(cypher, timeout=timeout or self.settings.query_timeout_s)
        records, _, _ = self.driver.execute_query(
            q, params, database_=self.database, routing_=RoutingControl.READ
        )
        return [r.data() for r in records]

    def write(self, cypher: str, **params: Any) -> list[dict]:
        records, _, _ = self.driver.execute_query(
            cypher, params, database_=self.database, routing_=RoutingControl.WRITE
        )
        return [r.data() for r in records]

    def autocommit(self, cypher: str, **params: Any) -> None:
        """Implicit transaction, required for CALL { ... } IN TRANSACTIONS."""
        with self.driver.session(database=self.database) as s:
            s.run(cypher, params).consume()

    def write_batches(self, cypher: str, rows: Iterable[dict], batch_size: int = 2000, **params: Any) -> int:
        batch: list[dict] = []
        total = 0
        for row in rows:
            batch.append(row)
            if len(batch) >= batch_size:
                self.write(cypher, rows=batch, **params)
                total += len(batch)
                batch = []
        if batch:
            self.write(cypher, rows=batch, **params)
            total += len(batch)
        return total

    def explain(self, cypher: str, **params: Any) -> dict:
        """Return the EXPLAIN plan as a nested dict (no execution)."""
        with self.driver.session(database=self.database, default_access_mode="READ") as s:
            summary = s.run("EXPLAIN " + cypher, params).consume()
            return _plan_to_dict(summary.plan)

    def profile(self, cypher: str, **params: Any) -> dict:
        with self.driver.session(database=self.database, default_access_mode="READ") as s:
            summary = s.run("PROFILE " + cypher, params).consume()
            return _plan_to_dict(summary.profile)


def _plan_to_dict(plan: Any) -> dict:
    if plan is None:
        return {}
    if isinstance(plan, dict):
        children = plan.get("children", [])
        return {
            "operatorType": plan.get("operatorType", ""),
            "args": plan.get("args", {}),
            "dbHits": plan.get("dbHits", 0),
            "rows": plan.get("rows", 0),
            "children": [_plan_to_dict(c) for c in children],
        }
    return {
        "operatorType": getattr(plan, "operator_type", ""),
        "args": dict(getattr(plan, "arguments", {}) or {}),
        "dbHits": getattr(plan, "db_hits", 0),
        "rows": getattr(plan, "rows", 0),
        "children": [_plan_to_dict(c) for c in getattr(plan, "children", [])],
    }


def plan_operators(plan: dict) -> list[str]:
    ops = [plan.get("operatorType", "")]
    for c in plan.get("children", []):
        ops.extend(plan_operators(c))
    return [o for o in ops if o]


def total_db_hits(plan: dict) -> int:
    return int(plan.get("dbHits", 0) or 0) + sum(total_db_hits(c) for c in plan.get("children", []))
