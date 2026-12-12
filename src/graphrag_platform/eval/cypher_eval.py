"""LLM-generated Cypher evaluation (templates disabled, leave-one-intent-out few-shot).

For each sampled question, under both the original and an unseen phrasing, the LLM must write the
Cypher itself. The question's own intent template is removed from the few-shot examples, so the
model cannot copy the answer pattern. Every query passes the same guardrails as production.
"""

from __future__ import annotations

import random
import statistics
import time
from collections import defaultdict

from ..datagen.base import Dataset
from ..datagen.holdout import holdout_dataset
from ..datagen.holdout2 import base_datasets, holdout2_dataset
from ..datagen.paraphrase import paraphrase_dataset
from ..db import Graph
from ..llm import LLM
from ..retrieval.graph import Text2CypherRetriever
from .llm_eval import sample_questions
from .metrics import set_prf


def question_sets(datasets: list[Dataset], names: tuple[str, ...]) -> list[tuple[str, list[Dataset]]]:
    build = {"original": lambda d: d, "unseen": paraphrase_dataset, "holdout": holdout_dataset}
    return [(n, [holdout2_dataset(d) for d in base_datasets()] if n == "holdout2"
             else [build[n](d) for d in datasets]) for n in names]


def bootstrap_ci(values: list[float], samples: int = 2000, seed: int = 3) -> list[float]:
    """95% percentile bootstrap interval for the mean."""
    rng = random.Random(seed)
    means = sorted(statistics.fmean(rng.choices(values, k=len(values))) for _ in range(samples))
    return [round(means[int(0.025 * samples)], 3), round(means[int(0.975 * samples) - 1], 3)]


def run_cypher_eval(graph: Graph, datasets: list[Dataset], llm: LLM, per_category: int = 3,
                    sets: tuple[str, ...] = ("original", "unseen")) -> dict:
    """per_category=0 runs every question of each set."""
    rows = []
    for phrasing, dss in question_sets(datasets, sets):
        sample = [(d, q) for d in dss for q in d.questions] if not per_category \
            else sample_questions(dss, per_category)
        for ds, q in sample:
            r = Text2CypherRetriever(graph, ds.domain, llm, use_templates=False, exclude_intents=(q.intent,))
            t0 = time.perf_counter()
            try:
                res = r.retrieve(q.question, ds.tenant_id, q.target_label)
                ids, err = res.ids(q.target_label), None
            except Exception as e:  # recorded, never hidden
                res, ids, err = None, [], f"{type(e).__name__}: {e}"[:300]
            m = set_prf(ids, q.gold)
            rows.append({
                "question_id": q.id, "phrasing": phrasing, "domain": ds.domain, "category": q.category,
                "intent": q.intent, "question": q.question, "gold_size": len(q.gold), "pred_size": len(ids),
                **m, "executed": bool(res and res.cypher), "attempts": res.attempts if res else 0,
                "guardrail_codes": res.guardrail_codes if res else [], "cypher": res.cypher[-1] if res and res.cypher
                else None, "warnings": res.warnings[-3:] if res else [], "error": err,
                "latency_ms": (time.perf_counter() - t0) * 1000,
            })
    return summarize_cypher_eval(rows)


def summarize_cypher_eval(rows: list[dict]) -> dict:
    def agg(rs: list[dict]) -> dict:
        return {
            "n": len(rs),
            "executed_rate": round(sum(r["executed"] for r in rs) / len(rs), 3),
            "first_try_rate": round(sum(r["executed"] and r["attempts"] == 1 for r in rs) / len(rs), 3),
            "guardrail_block_rate": round(sum(bool(r["guardrail_codes"]) for r in rs) / len(rs), 3),
            "f1": round(statistics.fmean(r["f1"] for r in rs), 3),
            "f1_ci95": bootstrap_ci([r["f1"] for r in rs]),
            "exact": round(statistics.fmean(r["exact"] for r in rs), 3),
            "mean_attempts": round(statistics.fmean(r["attempts"] for r in rs), 2),
            "p50_ms": round(statistics.median(r["latency_ms"] for r in rs), 0),
        }

    by_p, by_pc = defaultdict(list), defaultdict(list)
    for r in rows:
        by_p[r["phrasing"]].append(r)
        by_pc[f"{r['phrasing']}|{r['category']}"].append(r)
    codes: dict[str, int] = defaultdict(int)
    for r in rows:
        for c in r["guardrail_codes"]:
            codes[c] += 1
    return {"overall": {k: agg(v) for k, v in by_p.items()},
            "by_category": {k: agg(v) for k, v in sorted(by_pc.items())},
            "guardrail_codes": dict(codes), "rows": rows}


def render_cypher_markdown(s: dict, meta: dict) -> str:
    L = ["# LLM-generated Cypher evaluation", "",
         f"Model `{meta['model']}` · Neo4j {meta.get('neo4j_version', '?')} · templates **disabled** · "
         "few-shot examples exclude the question's own intent (leave-one-intent-out)", "",
         "| Phrasing | n | Executed | First try | Guardrail blocks | F1 | F1 95% CI | Exact | Mean attempts | p50 ms |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for k, v in s["overall"].items():
        L.append(f"| {k} | {v['n']} | {v['executed_rate']} | {v['first_try_rate']} | {v['guardrail_block_rate']} | "
                 f"{v['f1']} | {v['f1_ci95'][0]} to {v['f1_ci95'][1]} | {v['exact']} | {v['mean_attempts']} | "
                 f"{v['p50_ms']:.0f} |")
    L += ["", "## By category", "", "| Phrasing | Category | n | Executed | F1 | Exact |", "|---|---|---|---|---|---|"]
    for k, v in s["by_category"].items():
        p, c = k.split("|")
        L.append(f"| {p} | {c} | {v['n']} | {v['executed_rate']} | {v['f1']} | {v['exact']} |")
    L += ["", f"Guardrail rejections by code: `{s['guardrail_codes'] or 'none'}`", "",
          "Executed = produced a query that passed the guardrails and EXPLAIN plan checks and ran. "
          "Generated queries are in `per_question.jsonl`.", ""]
    return "\n".join(L)
