"""Flip relationship arrows that contradict the ontology (a common LLM Text2Cypher error)."""

from __future__ import annotations

import re

from ..ontology import DOMAINS

_NODE = r"\((?:[^()]|\([^()]*\))*\)"
_HOP = re.compile(rf"(?P<a>{_NODE})(?P<left>\s*<?-)\[(?P<rel>[^\]]*)\](?P<right>->?\s*)(?=(?P<b>{_NODE}))")


def _labels(node: str, known: set[str], by_var: dict[str, set[str]], ids: dict[str, str]) -> set[str]:
    head = node.split("{")[0]
    found = {x for x in re.findall(r":\s*`?(\w+)", head) if x in known}
    var = re.match(r"\(\s*(\w+)", node)
    if var:
        found |= by_var.get(var.group(1), set())
    literal = re.search(r"\bid\s*:\s*'([^']+)'", node)
    if literal and literal.group(1) in ids:
        found.add(ids[literal.group(1)])
    return found


def fix_directions(cypher: str, domain: str, ids: dict[str, str] | None = None) -> str:
    """Return cypher with arrows reversed where only the reverse direction exists in the ontology.

    ids maps known entity ids to their class label, for nodes written as (:Entity {id: '...'}).
    Undirected, untyped, multi-type and ambiguous relationships are left unchanged.
    """
    d = DOMAINS[domain]
    known, ids = set(d.classes), ids or {}
    by_var: dict[str, set[str]] = {}
    for var, label in re.findall(r"\(\s*(\w+)\s*(?::\s*Entity\s*)?:\s*(\w+)", cypher):
        if label in known:
            by_var.setdefault(var, set()).add(label)
    for var, literal in re.findall(r"\(\s*(\w+)[^(){}]*\{[^{}]*\bid\s*:\s*'([^']+)'", cypher):
        if literal in ids:
            by_var.setdefault(var, set()).add(ids[literal])

    def allowed(rel: str, src: set[str], dst: set[str]) -> bool:
        return any(r.name == rel and (not src or src & set(r.source.split("|")))
                   and (not dst or dst & set(r.target.split("|"))) for r in d.relationships)

    edits = []
    for m in _HOP.finditer(cypher):
        forward, backward = m["right"].lstrip().startswith("->"), m["left"].lstrip().startswith("<")
        types = re.match(r"\s*\w*\s*:\s*(\w+)\s*(?![|\w])", m["rel"])
        if forward == backward or not types:
            continue
        a, b = _labels(m["a"], known, by_var, ids), _labels(m["b"], known, by_var, ids)
        if not a or not b:
            continue
        src, dst = (a, b) if forward else (b, a)
        if not allowed(types[1], src, dst) and allowed(types[1], dst, src):
            left, right = ("<-", "-") if forward else ("-", "->")
            edits.append((m.start("left"), m.end("right"), f"{left}[{m['rel']}]{right}"))
    for start, end, text in reversed(edits):
        cypher = cypher[:start] + text + cypher[end:]
    return cypher
