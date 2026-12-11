"""Deterministic retrieval / answer metrics over entity-id answer sets."""

from __future__ import annotations

import math
import statistics


def set_prf(pred: list[str], gold: list[str]) -> dict[str, float]:
    p, g = set(pred), set(gold)
    tp = len(p & g)
    precision = tp / len(p) if p else 0.0
    recall = tp / len(g) if g else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"precision": precision, "recall": recall, "f1": f1, "exact": float(p == g)}


def recall_at_k(ranked: list[str], gold: list[str], k: int) -> float:
    g = set(gold)
    return len(set(ranked[:k]) & g) / len(g) if g else 0.0


def mrr(ranked: list[str], gold: list[str]) -> float:
    g = set(gold)
    for i, x in enumerate(ranked):
        if x in g:
            return 1.0 / (i + 1)
    return 0.0


def ndcg_at_k(ranked: list[str], gold: list[str], k: int) -> float:
    g = set(gold)
    dcg = sum(1.0 / math.log2(i + 2) for i, x in enumerate(ranked[:k]) if x in g)
    idcg = sum(1.0 / math.log2(i + 2) for i in range(min(len(g), k)))
    return dcg / idcg if idcg else 0.0


def percentile(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = min(len(s) - 1, max(0, math.ceil(q / 100 * len(s)) - 1))
    return s[idx]


def summarize(rows: list[dict], keys: tuple[str, ...]) -> dict[str, float]:
    out = {k: round(statistics.fmean(r[k] for r in rows), 4) if rows else 0.0 for k in keys}
    lat = [r["latency_ms"] for r in rows]
    out["p50_ms"] = round(percentile(lat, 50), 1)
    out["p95_ms"] = round(percentile(lat, 95), 1)
    out["n"] = len(rows)
    return out
