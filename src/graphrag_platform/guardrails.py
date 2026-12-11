"""Text2Cypher security guardrails.

Layered defence for model-generated Cypher:
  1. static checks on a literal/comment-stripped copy of the query
     (write clauses, admin/write procedures, multiple statements, unbounded paths),
  2. mandatory tenant scoping via the $tenant parameter,
  3. LIMIT injection,
  4. EXPLAIN-plan checks (no write operators, no cartesian products) before execution,
  5. execution as a read-only transaction with a timeout (see db.Graph.read).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .db import plan_operators

WRITE_CLAUSES = re.compile(
    r"\b(CREATE|MERGE|DELETE|DETACH|SET|REMOVE|DROP|FOREACH|GRANT|DENY|REVOKE|ALTER|RENAME|"
    r"START\s+DATABASE|STOP\s+DATABASE|TERMINATE|LOAD\s+CSV|USE|IN\s+TRANSACTIONS)\b",
    re.IGNORECASE,
)
ALLOWED_PROCEDURES = re.compile(
    r"^(db\.index\.(vector|fulltext)\.query(Nodes|Relationships)|db\.labels|db\.relationshipTypes|"
    r"apoc\.path\.(subgraphAll|subgraphNodes|expand|expandConfig|spanningTree)|"
    r"apoc\.coll\.\w+|apoc\.text\.\w+|apoc\.meta\.schema|"
    r"gds\.[\w.]+\.stream(\.estimate)?)$",
    re.IGNORECASE,
)
CALL_PROC = re.compile(r"\bCALL\s+([\w.`]+)\s*\(", re.IGNORECASE)
CALL_SUBQUERY = re.compile(r"\bCALL\s*\{", re.IGNORECASE)
VAR_LENGTH = re.compile(r"\*\s*(\d*)\s*(\.\.\s*(\d*))?\s*\]")
LIMIT = re.compile(r"\bLIMIT\s+(\d+|\$\w+)\s*$", re.IGNORECASE)
STRINGS = re.compile(r"'(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\"")
COMMENTS = re.compile(r"//[^\n]*|/\*.*?\*/", re.DOTALL)
BACKTICKS = re.compile(r"`[^`]*`")
FORBIDDEN_PLAN_OPS = ("Create", "Merge", "Delete", "SetProperty", "SetLabels", "RemoveLabels",
                      "SetNodeProperty", "SetRelationshipProperty", "Foreach", "LoadCSV",
                      "EmptyResult")


class GuardrailViolation(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code


@dataclass
class GuardResult:
    cypher: str
    warnings: list[str] = field(default_factory=list)


def _sanitized(cypher: str) -> str:
    """Remove comments, string literals and backticked names so keywords hidden in them
    neither trigger false positives nor smuggle anything past the checks."""
    s = COMMENTS.sub(" ", cypher)
    s = STRINGS.sub("''", s)
    return s


def check_cypher(cypher: str, max_hops: int = 6, max_rows: int = 200,
                 require_tenant: bool = True) -> GuardResult:
    if not cypher or not cypher.strip():
        raise GuardrailViolation("EMPTY", "empty query")
    warnings: list[str] = []
    q = cypher.strip().rstrip(";").strip()
    s = _sanitized(q)
    if ";" in s:
        raise GuardrailViolation("MULTI_STATEMENT", "multiple statements are not allowed")
    plain = BACKTICKS.sub("x", s)
    m = WRITE_CLAUSES.search(plain)
    if m:
        raise GuardrailViolation("WRITE_CLAUSE", f"write/admin clause {m.group(1).upper()!r} is not allowed")
    if CALL_SUBQUERY.search(plain):
        raise GuardrailViolation("SUBQUERY", "CALL { } subqueries are not allowed in generated Cypher")
    for proc in CALL_PROC.findall(s):
        name = proc.replace("`", "")
        if not ALLOWED_PROCEDURES.match(name):
            raise GuardrailViolation("PROCEDURE", f"procedure {name!r} is not on the allow-list")
    if re.search(r"\b(EXPLAIN|PROFILE)\b", plain, re.IGNORECASE):
        raise GuardrailViolation("PLAN_PREFIX", "EXPLAIN/PROFILE prefixes are added by the platform only")
    for lo, rng, hi in VAR_LENGTH.findall(plain):
        if not rng:  # *n  or bare *
            if not lo:
                raise GuardrailViolation("UNBOUNDED_PATH", "unbounded variable-length path '*'")
            if int(lo) > max_hops:
                raise GuardrailViolation("PATH_TOO_LONG", f"path length {lo} exceeds {max_hops}")
        else:
            if not hi:
                raise GuardrailViolation("UNBOUNDED_PATH", "variable-length path needs an upper bound")
            if int(hi) > max_hops:
                raise GuardrailViolation("PATH_TOO_LONG", f"path upper bound {hi} exceeds {max_hops}")
    if require_tenant and "$tenant" not in s:
        raise GuardrailViolation("TENANT_SCOPE", "query must filter on tenant_id = $tenant")
    if not re.search(r"\bRETURN\b", plain, re.IGNORECASE):
        raise GuardrailViolation("NO_RETURN", "read queries must RETURN results")
    lm = LIMIT.search(q)
    if lm is None:
        q = f"{q}\nLIMIT {max_rows}"
        warnings.append("LIMIT injected")
    elif lm.group(1).isdigit() and int(lm.group(1)) > max_rows:
        q = q[: lm.start()] + f"LIMIT {max_rows}"
        warnings.append(f"LIMIT reduced to {max_rows}")
    return GuardResult(q, warnings)


SCAN_OPS = ("AllNodesScan", "NodeByLabelScan", "DirectedAllRelationshipsScan", "UndirectedAllRelationshipsScan")


def check_plan(plan: dict) -> None:
    """Reject write operators anywhere, and cartesian products whose inputs are full scans
    (a product of two index seeks is a cheap, legitimate plan)."""
    op = plan.get("operatorType", "").split("@")[0]
    if op.startswith("CartesianProduct"):
        if any(o.split("@")[0].startswith(SCAN_OPS) for o in plan_operators(plan)[1:]):
            raise GuardrailViolation("PLAN", "cartesian product over full scans")
    elif any(op.startswith(bad) for bad in FORBIDDEN_PLAN_OPS):
        raise GuardrailViolation("PLAN", f"plan contains forbidden operator {op}")
    for child in plan.get("children", []):
        check_plan(child)
