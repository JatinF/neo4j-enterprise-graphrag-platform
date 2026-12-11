"""LLM answer evaluation: RAGAS-style metrics + LLM-as-judge, calibrated against ground truth.

For each sampled question and strategy (conventional vector RAG vs GraphRAG router):
  1. retrieve context, 2. generate an answer with the *generator* LLM restricted to that context,
  3. score it with the *judge* LLM.

Metrics (definitions follow RAGAS; implemented directly so any provider, including a local
Ollama model, can act as judge without framework lock-in):
  * faithfulness: share of answer claims supported by the retrieved context
  * answer_relevancy: does the answer address the question (0-1)
  * context_recall: share of gold answer entities present in the retrieved context (deterministic)
  * answer_recall / answer_precision: gold entity names found in the answer text (deterministic)
  * judge_correctness: judge's 0-1 correctness given the reference answer
Judge calibration: agreement between judge_correctness >= 0.5 and deterministic answer F1 >= 0.5,
reported with Cohen's kappa (the ground truth plays the role of human labels).
"""

from __future__ import annotations

import json
import random
import re
import statistics
import time
from collections import defaultdict

from ..datagen.base import Dataset, Question
from ..db import Graph
from ..embeddings import Embedder
from ..explain import citations
from ..llm import LLM
from ..models import canonicalize
from ..retrieval import RouterRetriever, VectorRetriever

GEN_SYSTEM = ("You answer questions using ONLY the provided context. List every matching entity by its "
              "exact name. If the context is insufficient, say 'insufficient evidence'. Be concise.")
JUDGE_SYSTEM = "You are a strict evaluator of retrieval-augmented answers. Reply with JSON only."
JUDGE_PROMPT = """Question: {question}

Retrieved context:
{context}

Answer to evaluate:
{answer}

Reference answer (ground truth): {reference}

Score each from 0.0 to 1.0:
- "faithfulness": fraction of the answer's claims that are supported by the retrieved context.
- "answer_relevancy": how directly the answer addresses the question.
- "correctness": how well the answer matches the reference answer (1.0 = same entities).
Return JSON: {{"faithfulness": x, "answer_relevancy": x, "correctness": x, "reason": "<one sentence>"}}"""


def sample_questions(datasets: list[Dataset], per_category: int, seed: int = 5) -> list[tuple[Dataset, Question]]:
    rng = random.Random(seed)
    out = []
    for ds in datasets:
        by_cat: dict[str, list[Question]] = defaultdict(list)
        for q in ds.questions:
            if len(q.gold) <= 15:  # keep reference answers short enough for small judges
                by_cat[q.category].append(q)
        for cat in sorted(by_cat):
            qs = by_cat[cat]
            out += [(ds, q) for q in rng.sample(qs, min(per_category, len(qs)))]
    return out


def context_for(graph: Graph, tenant: str, res, max_chars: int = 3500) -> str:
    parts = []
    if res.items and res.strategy != "vector_rag":
        parts.append("Graph query results: " + "; ".join(f"{i.name} ({i.label})" for i in res.items[:30]))
        cites = citations(graph, tenant, [i.id for i in res.items[:10]], per_entity=1)
        parts += [c["snippet"] for cs in cites.values() for c in cs]
    else:
        parts += [c.text for c in res.chunks]
    return "\n".join(f"- {p}" for p in parts)[:max_chars]


def name_hits(text: str, names: list[str]) -> list[str]:
    t = canonicalize(text)
    return [n for n in names if re.search(rf"(?<![\w-]){re.escape(canonicalize(n))}(?![\w-])", t)]


def parse_scores(text: str) -> dict:
    m = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        d = json.loads(m.group(0)) if m else {}
    except json.JSONDecodeError:
        d = {}
    out = {}
    for k in ("faithfulness", "answer_relevancy", "correctness"):
        try:
            out[k] = min(1.0, max(0.0, float(d.get(k, 0.0))))
        except (TypeError, ValueError):
            out[k] = 0.0
    out["reason"] = str(d.get("reason", ""))[:300]
    out["parsed"] = bool(d)
    return out


def cohen_kappa(a: list[bool], b: list[bool]) -> float:
    n = len(a)
    if not n:
        return 0.0
    po = sum(x == y for x, y in zip(a, b, strict=True)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def run_llm_eval(graph: Graph, embedder: Embedder, datasets: list[Dataset], generator: LLM, judge: LLM,
                 per_category: int = 4) -> dict:
    rows = []
    sample = sample_questions(datasets, per_category)
    for ds, q in sample:
        gold_names = [ds.name_of(g) for g in q.gold]
        for strat in (VectorRetriever(graph, embedder, k=10), RouterRetriever(graph, embedder, ds.domain)):
            t0 = time.perf_counter()
            res = strat.retrieve(q.question, ds.tenant_id, q.target_label)
            ctx = context_for(graph, ds.tenant_id, res)
            answer = generator.complete(GEN_SYSTEM, f"Context:\n{ctx}\n\nQuestion: {q.question}\nAnswer:", 400)
            scores = parse_scores(judge.complete(JUDGE_SYSTEM, JUDGE_PROMPT.format(
                question=q.question, context=ctx, answer=answer, reference=", ".join(gold_names)), 300))
            hits = name_hits(answer, gold_names)
            ctx_hits = name_hits(ctx, gold_names)
            mentioned = len(re.findall(r"\b(Study|Medication|Condition|Organization|Policy|Customer|Account|"
                                       r"Evidence|Research|Holdings|Trading)\b", answer)) or 1
            a_rec = len(hits) / len(gold_names)
            a_prec = min(1.0, len(hits) / mentioned)
            f1 = 2 * a_rec * a_prec / (a_rec + a_prec) if a_rec + a_prec else 0.0
            rows.append({
                "question_id": q.id, "domain": ds.domain, "category": q.category, "strategy": res.strategy,
                "question": q.question, "answer": answer[:1500], "reference": gold_names,
                "context_recall": len(ctx_hits) / len(gold_names), "answer_recall": a_rec,
                "answer_precision": a_prec, "answer_f1": f1, **scores,
                "latency_ms": (time.perf_counter() - t0) * 1000,
            })
    return summarize_llm_eval(rows)


def summarize_llm_eval(rows: list[dict]) -> dict:
    keys = ("faithfulness", "answer_relevancy", "correctness", "context_recall", "answer_recall",
            "answer_precision", "answer_f1")
    by: dict[str, list[dict]] = defaultdict(list)
    by_cat: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by[r["strategy"]].append(r)
        by_cat[f"{r['strategy']}|{r['category']}"].append(r)

    def agg(rs):
        return {k: round(statistics.fmean(r[k] for r in rs), 3) for k in keys} | {"n": len(rs)}

    judge = [r["correctness"] >= 0.5 for r in rows]
    truth = [r["answer_f1"] >= 0.5 for r in rows]
    return {
        "overall": {s: agg(rs) for s, rs in by.items()},
        "by_category": {k: agg(rs) for k, rs in by_cat.items()},
        "judge_calibration": {
            "agreement": round(sum(a == b for a, b in zip(judge, truth, strict=True)) / len(rows), 3) if rows else 0,
            "cohen_kappa": round(cohen_kappa(judge, truth), 3),
            "parse_rate": round(sum(r["parsed"] for r in rows) / len(rows), 3) if rows else 0,
        },
        "rows": rows,
    }


LABELS = {"vector_rag": "Vector RAG (baseline)", "graphrag_router": "GraphRAG router"}


def render_llm_markdown(s: dict, meta: dict) -> str:
    L = ["# LLM answer evaluation: RAGAS-style metrics + LLM-as-judge", "",
         f"Generator `{meta['generator']}` · judge `{meta['judge']}` · Neo4j {meta.get('neo4j_version', '?')} · "
         f"embedder `{meta.get('embedder')}` · {sum(v['n'] for v in s['overall'].values())} answers", "",
         "| Strategy | n | Faithfulness | Answer relevancy | Judge correctness | Context recall | "
         "Answer recall | Answer F1 |", "|---|---|---|---|---|---|---|---|"]
    for k, v in s["overall"].items():
        L.append(f"| {LABELS.get(k, k)} | {v['n']} | {v['faithfulness']:.3f} | {v['answer_relevancy']:.3f} | "
                 f"{v['correctness']:.3f} | {v['context_recall']:.3f} | {v['answer_recall']:.3f} | "
                 f"{v['answer_f1']:.3f} |")
    L += ["", "## Judge correctness by category", "", "| Strategy | Category | n | Judge correctness | Context recall |",
          "|---|---|---|---|---|"]
    for k, v in sorted(s["by_category"].items()):
        st, cat = k.split("|")
        L.append(f"| {LABELS.get(st, st)} | {cat} | {v['n']} | {v['correctness']:.3f} | {v['context_recall']:.3f} |")
    c = s["judge_calibration"]
    L += ["", "## Judge calibration against ground truth", "",
          f"- Agreement (judge correctness ≥ 0.5 vs deterministic answer F1 ≥ 0.5): **{c['agreement']}**",
          f"- Cohen's κ: **{c['cohen_kappa']}**",
          f"- Judge JSON parse rate: {c['parse_rate']}", "",
          "Context recall and answer recall/F1 are deterministic (gold entity names in text); faithfulness, "
          "relevancy and correctness come from the judge. A small open model is used so the run needs no API "
          "key; set `JUDGE_PROVIDER`/`JUDGE_MODEL` to use a stronger judge.", ""]
    return "\n".join(L)
