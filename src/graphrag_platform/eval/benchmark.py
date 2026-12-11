"""Conventional RAG vs GraphRAG benchmark against generator ground truth.

Each strategy returns a ranked list of entity ids of the question's target label;
we score it against the gold set injected by the synthetic data generator.
"""

from __future__ import annotations

import json
import platform
import time
from collections import defaultdict
from dataclasses import asdict
from datetime import UTC, datetime
from pathlib import Path

from ..datagen.base import Dataset
from ..db import Graph
from ..embeddings import Embedder
from ..resolution import candidates, cluster, make_noisy_records, pairwise_prf
from ..retrieval.graph import GraphExpandRetriever, RouterRetriever, Text2CypherRetriever
from ..retrieval.search import HybridRetriever, VectorRetriever
from .metrics import mrr, ndcg_at_k, recall_at_k, set_prf, summarize

METRIC_KEYS = ("precision", "recall", "f1", "exact", "recall@10", "mrr", "ndcg@10")


def strategies(graph: Graph, embedder: Embedder, domain: str) -> list:
    return [
        VectorRetriever(graph, embedder, k=10),
        HybridRetriever(graph, embedder, k=10),
        GraphExpandRetriever(graph, embedder, domain),
        Text2CypherRetriever(graph, domain),
        RouterRetriever(graph, embedder, domain),
    ]


def run_benchmark(graph: Graph, embedder: Embedder, datasets: list[Dataset]) -> dict:
    per_question: list[dict] = []
    for ds in datasets:
        for strat in strategies(graph, embedder, ds.domain):
            for q in ds.questions:
                t0 = time.perf_counter()
                try:
                    res = strat.retrieve(q.question, ds.tenant_id, q.target_label)
                    ranked = res.ids(q.target_label)
                    error = None
                except Exception as e:  # recorded, never hidden
                    ranked, error = [], f"{type(e).__name__}: {e}"[:300]
                latency = (time.perf_counter() - t0) * 1000
                m = set_prf(ranked, q.gold)
                per_question.append({
                    "question_id": q.id, "domain": ds.domain, "category": q.category, "intent": q.intent,
                    "strategy": strat.name, "question": q.question, "gold_size": len(q.gold),
                    "pred_size": len(ranked), **m,
                    "recall@10": recall_at_k(ranked, q.gold, 10), "mrr": mrr(ranked, q.gold),
                    "ndcg@10": ndcg_at_k(ranked, q.gold, 10), "latency_ms": latency, "error": error,
                })
    return aggregate(per_question)


def aggregate(per_question: list[dict]) -> dict:
    by_strategy: dict[str, list[dict]] = defaultdict(list)
    by_cat: dict[tuple[str, str], list[dict]] = defaultdict(list)
    by_dom: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for r in per_question:
        by_strategy[r["strategy"]].append(r)
        by_cat[(r["strategy"], r["category"])].append(r)
        by_dom[(r["strategy"], r["domain"])].append(r)
    return {
        "overall": {s: summarize(rows, METRIC_KEYS) for s, rows in by_strategy.items()},
        "by_category": {f"{s}|{c}": summarize(rows, METRIC_KEYS) for (s, c), rows in by_cat.items()},
        "by_domain": {f"{s}|{d}": summarize(rows, METRIC_KEYS) for (s, d), rows in by_dom.items()},
        "errors": sum(1 for r in per_question if r["error"]),
        "per_question": per_question,
    }


def run_entity_resolution_eval(names: list[str], threshold: float = 0.85) -> dict:
    records, gold = make_noisy_records(names)
    pairs = candidates(records, threshold=0.5)
    out = {}
    for t in (0.75, 0.8, threshold, 0.9, 0.95):
        out[str(t)] = pairwise_prf(cluster([r["id"] for r in records], pairs, t), gold)
    return {"records": len(records), "entities": len(names), "by_threshold": out}


def write_results(result: dict, er: dict, datasets: list[Dataset], out_dir: Path, meta: dict) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    with (out_dir / "per_question.jsonl").open("w", encoding="utf-8") as f:
        for r in result["per_question"]:
            f.write(json.dumps(r) + "\n")
    summary = {k: v for k, v in result.items() if k != "per_question"}
    summary["entity_resolution"] = er
    summary["datasets"] = {d.domain: d.stats() for d in datasets}
    summary["meta"] = {**meta, "generated_at": datetime.now(UTC).isoformat(),
                       "python": platform.python_version()}
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (out_dir / "summary.md").write_text(render_markdown(summary), encoding="utf-8")
    (out_dir / "questions.json").write_text(
        json.dumps([asdict(q) for d in datasets for q in d.questions], indent=1), encoding="utf-8")
    return out_dir


STRATEGY_LABELS = {
    "vector_rag": "R1 Vector RAG (baseline)",
    "hybrid_rag": "R2 Hybrid RAG (vector + full-text, RRF)",
    "graph_expand": "R3 GraphRAG local expansion",
    "text2cypher": "R4 Text2Cypher (template catalogue)",
    "graphrag_router": "R6 GraphRAG router",
}


def render_markdown(s: dict) -> str:
    lines = ["# Benchmark results: conventional RAG vs GraphRAG", "",
             f"Generated {s['meta']['generated_at']} · Neo4j {s['meta'].get('neo4j_version', '?')} · "
             f"embedder `{s['meta'].get('embedder')}` · errors: {s['errors']}", "",
             "## Overall (all questions)", "",
             "| Strategy | n | Precision | Recall | F1 | Exact | MRR | nDCG@10 | p50 ms | p95 ms |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for k, v in s["overall"].items():
        lines.append(f"| {STRATEGY_LABELS.get(k, k)} | {v['n']} | {v['precision']:.3f} | {v['recall']:.3f} | "
                     f"{v['f1']:.3f} | {v['exact']:.3f} | {v['mrr']:.3f} | {v['ndcg@10']:.3f} | "
                     f"{v['p50_ms']} | {v['p95_ms']} |")
    lines += ["", "## F1 by question category", ""]
    cats = sorted({k.split("|")[1] for k in s["by_category"]})
    strats = list(s["overall"])
    lines.append("| Strategy | " + " | ".join(cats) + " |")
    lines.append("|---|" + "---|" * len(cats))
    for st in strats:
        cells = [f"{s['by_category'][f'{st}|{c}']['f1']:.3f}" if f"{st}|{c}" in s["by_category"] else "-"
                 for c in cats]
        lines.append(f"| {STRATEGY_LABELS.get(st, st)} | " + " | ".join(cells) + " |")
    lines += ["", "## F1 by domain", "", "| Strategy | healthcare | finance |", "|---|---|---|"]
    for st in strats:
        cells = [f"{s['by_domain'][f'{st}|{d}']['f1']:.3f}" if f"{st}|{d}" in s["by_domain"] else "-"
                 for d in ("healthcare", "finance")]
        lines.append(f"| {STRATEGY_LABELS.get(st, st)} | " + " | ".join(cells) + " |")
    er = s["entity_resolution"]
    lines += ["", f"## Entity resolution ({er['entities']} entities, {er['records']} records with injected variants)",
              "", "| Threshold | Precision | Recall | F1 |", "|---|---|---|---|"]
    for t, m in er["by_threshold"].items():
        lines.append(f"| {t} | {m['precision']:.3f} | {m['recall']:.3f} | {m['f1']:.3f} |")
    lines += ["", "## Datasets", ""]
    for d, st in s["datasets"].items():
        lines.append(f"- **{d}**: " + ", ".join(f"{k} {v}" for k, v in st.items()))
    lines += ["", "Gold answers come from the synthetic generators' injected ground truth. R4 uses the "
              "curated template catalogue with in-distribution phrasing, so treat it as an upper bound "
              "for LLM-generated Cypher.", ""]
    return "\n".join(lines)
