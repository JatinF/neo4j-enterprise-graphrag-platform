"""Authentication (JWT), role-based access control and audit logging.

App-level RBAC mirrors the Neo4j Enterprise roles in cypher/security/rbac_enterprise.cypher,
so restricted properties are protected even on Community edition (defence in depth).
"""

from __future__ import annotations

import json
import threading
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import jwt

from .ontology import DOMAINS

ROLES: dict[str, dict[str, Any]] = {
    "viewer": {"domains": {"healthcare", "finance"}, "restricted": False, "text2cypher": False,
               "audit": False, "admin": False},
    "analyst": {"domains": {"healthcare", "finance"}, "restricted": False, "text2cypher": True,
                "audit": False, "admin": False},
    "investigator": {"domains": {"finance"}, "restricted": True, "text2cypher": True,
                     "audit": False, "admin": False},
    "auditor": {"domains": {"healthcare", "finance"}, "restricted": False, "text2cypher": False,
                "audit": True, "admin": False},
    "admin": {"domains": {"healthcare", "finance"}, "restricted": True, "text2cypher": True,
              "audit": True, "admin": True},
}

TENANTS = {"healthcare": "healthcare-demo", "finance": "finance-demo"}

ALWAYS_HIDDEN = {"embedding", "summary_embedding"}


@dataclass(frozen=True)
class Principal:
    subject: str
    role: str
    tenants: tuple[str, ...]

    def can(self, permission: str) -> bool:
        return bool(ROLES[self.role].get(permission))

    def can_domain(self, domain: str) -> bool:
        return domain in ROLES[self.role]["domains"] and TENANTS[domain] in self.tenants


class AuthError(PermissionError):
    pass


def issue_token(secret: str, subject: str, role: str, tenants: list[str], ttl_s: int = 3600) -> str:
    if role not in ROLES:
        raise ValueError(f"unknown role {role}")
    now = int(time.time())
    return jwt.encode({"sub": subject, "role": role, "tenants": tenants, "iat": now, "exp": now + ttl_s},
                      secret, algorithm="HS256")


def verify_token(secret: str, token: str) -> Principal:
    try:
        claims = jwt.decode(token, secret, algorithms=["HS256"])
    except jwt.PyJWTError as e:
        raise AuthError(f"invalid token: {e}") from e
    role = claims.get("role")
    if role not in ROLES:
        raise AuthError("unknown role")
    return Principal(claims["sub"], role, tuple(claims.get("tenants", [])))


def restricted_props(domain: str) -> set[str]:
    return {p for props in DOMAINS[domain].restricted_properties.values() for p in props}


def redact(value: Any, principal: Principal, domain: str) -> Any:
    """Recursively drop restricted and internal properties from query results."""
    hidden = set(ALWAYS_HIDDEN)
    if not ROLES[principal.role]["restricted"]:
        hidden |= restricted_props(domain)
    return _redact(value, hidden)


def _redact(value: Any, hidden: set[str]) -> Any:
    if isinstance(value, dict):
        return {k: _redact(v, hidden) for k, v in value.items() if k not in hidden}
    if isinstance(value, list):
        return [_redact(v, hidden) for v in value]
    return value


class AuditLog:
    """Append-only JSON-lines audit log (ship to SIEM / Postgres in production)."""

    def __init__(self, path: str):
        self.path = Path(path)
        self._lock = threading.Lock()

    def record(self, principal: Principal | None, action: str, **details: Any) -> str:
        event_id = uuid.uuid4().hex
        event = {"id": event_id, "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                 "subject": principal.subject if principal else None,
                 "role": principal.role if principal else None, "action": action, **details}
        with self._lock, self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, default=str) + "\n")
        return event_id

    def tail(self, n: int = 100) -> list[dict]:
        if not self.path.exists():
            return []
        lines = self.path.read_text(encoding="utf-8").splitlines()[-n:]
        return [json.loads(x) for x in lines]
