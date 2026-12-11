"""Entity resolution: blocking -> pairwise scoring -> clustering -> merge.

Scoring combines string similarity (RapidFuzz), embedding cosine and graph-context
(shared-neighbour Jaccard). Clustering is connected components over pairs above the
threshold (the in-graph equivalent is GDS WCC over :SIMILAR_TO edges); pairs in the
grey zone are routed to human review.
"""

from __future__ import annotations

import random
import re
from collections import defaultdict
from dataclasses import dataclass

from rapidfuzz import fuzz

from .embeddings import Embedder, HashingEmbedder, cosine
from .models import canonicalize

_SUFFIXES = re.compile(r"\b(inc|ltd|llc|plc|corp|corporation|co|holdings|group|the)\b")


def normalize(name: str) -> str:
    return re.sub(r"\s+", " ", _SUFFIXES.sub(" ", canonicalize(name))).strip()


def block_key(name: str) -> str:
    n = normalize(name).replace(" ", "")
    return n[:3]


@dataclass
class Candidate:
    a: str
    b: str
    score: float
    string: float
    embed: float
    graph: float


def score_pair(na: str, nb: str, va: list[float], vb: list[float], neigh_a: set[str], neigh_b: set[str],
               weights: tuple[float, float, float] = (0.6, 0.25, 0.15)) -> tuple[float, float, float, float]:
    s = fuzz.token_set_ratio(normalize(na), normalize(nb)) / 100.0
    e = max(0.0, cosine(va, vb))
    union = neigh_a | neigh_b
    g = len(neigh_a & neigh_b) / len(union) if union else 0.0
    if not union:  # no graph context: renormalise over string + embedding
        w_s, w_e = weights[0] / (weights[0] + weights[1]), weights[1] / (weights[0] + weights[1])
        return w_s * s + w_e * e, s, e, g
    return weights[0] * s + weights[1] * e + weights[2] * g, s, e, g


def candidates(records: list[dict], embedder: Embedder | None = None, threshold: float = 0.6) -> list[Candidate]:
    """records: {id, name, neighbours?: set[str]}"""
    embedder = embedder or HashingEmbedder(256)
    vecs = dict(zip([r["id"] for r in records], embedder.embed([normalize(r["name"]) for r in records]),
                    strict=True))
    blocks: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        blocks[block_key(r["name"])].append(r)
    out = []
    for group in blocks.values():
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                a, b = group[i], group[j]
                sc, s, e, g = score_pair(a["name"], b["name"], vecs[a["id"]], vecs[b["id"]],
                                         set(a.get("neighbours", ())), set(b.get("neighbours", ())))
                if sc >= threshold:
                    out.append(Candidate(a["id"], b["id"], round(sc, 4), s, e, g))
    return out


def cluster(ids: list[str], pairs: list[Candidate], threshold: float) -> dict[str, str]:
    parent = {i: i for i in ids}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for p in pairs:
        if p.score >= threshold:
            ra, rb = find(p.a), find(p.b)
            if ra != rb:
                parent[max(ra, rb)] = min(ra, rb)
    return {i: find(i) for i in ids}


def pairwise_prf(pred: dict[str, str], gold: dict[str, str]) -> dict[str, float]:
    def pairs(assign: dict[str, str]) -> set[tuple[str, str]]:
        groups: dict[str, list[str]] = defaultdict(list)
        for k, v in assign.items():
            groups[v].append(k)
        return {(a, b) for g in groups.values() for i, a in enumerate(sorted(g)) for b in sorted(g)[i + 1:]}

    p, g = pairs(pred), pairs(gold)
    tp = len(p & g)
    prec = tp / len(p) if p else 1.0
    rec = tp / len(g) if g else 1.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return {"precision": round(prec, 4), "recall": round(rec, 4), "f1": round(f1, 4),
            "pred_pairs": len(p), "gold_pairs": len(g)}


def make_noisy_records(names: list[str], seed: int = 3, dup_rate: float = 0.4) -> tuple[list[dict], dict[str, str]]:
    """Inject realistic name variants (case, suffixes, typos, abbreviations) with ground truth."""
    rng = random.Random(seed)
    records, gold = [], {}
    for i, name in enumerate(names):
        base = f"e{i:04d}"
        records.append({"id": base, "name": name})
        gold[base] = base
        if rng.random() < dup_rate:
            for j in range(rng.randint(1, 2)):
                v = name
                op = rng.choice(["case", "suffix", "typo", "space"])
                if op == "case":
                    v = v.upper()
                elif op == "suffix":
                    v = v + rng.choice([" Inc", " Ltd", " Group", " Corp"])
                elif op == "typo" and len(v) > 6:
                    k = rng.randrange(2, len(v) - 1)
                    v = v[:k] + v[k + 1] + v[k] + v[k + 2:]
                else:
                    v = "  ".join(v.split())
                vid = f"{base}-d{j}"
                records.append({"id": vid, "name": v})
                gold[vid] = base
    return records, gold


def resolve_in_graph_cypher() -> str:
    """Merge a resolved cluster in Neo4j (requires APOC); originals kept as aliases."""
    return """
MATCH (e:Entity {tenant_id: $tenant}) WHERE e.resolution_cluster_id = $cluster
WITH e ORDER BY e.confidence DESC, e.id
WITH collect(e) AS nodes, collect(e.name) AS names, collect(e.id) AS ids
CALL apoc.refactor.mergeNodes(nodes, {properties: {aliases: 'combine', source_ids: 'combine', `.*`: 'discard'},
                                     mergeRels: true}) YIELD node
SET node.aliases = apoc.coll.toSet(coalesce(node.aliases, []) + names), node.merged_ids = ids
RETURN node.id AS survivor
"""
