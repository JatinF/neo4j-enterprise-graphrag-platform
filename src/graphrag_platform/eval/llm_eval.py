"""LLM answer evaluation: RAGAS-style metrics + LLM-as-judge, calibrated against ground truth.

For each sampled question and strategy (conventional vector RAG vs GraphRAG router):
  1. retrieve context, 2. generate an answer with the *generator* LLM restricted to that context,
  3. score it with the *judge* LLM.

Three answerers are compared: vector RAG and the GraphRAG router with answers written by the LLM, and
the GraphRAG router with answers composed from the graph rows (what the API returns for graph queries).

Metrics (definitions follow RAGAS; implemented directly so any provider, including a local
Ollama model, can act as judge without framework lock-in):
  * faithfulness: share of answer claims supported by the retrieved context
  * answer_relevancy: does the answer address the question (0-1)
  * context_recall: share of gold answer entities present in the retrieved context (deterministic)
  * answer_recall / answer_precision: gold entity names found in the answer text (deterministic)
  * grounding: share of entities named in the answer that the retrieved context contains (deterministic)
  * correctness: judge's holistic 0-1 correctness given the reference answer
  * rubric_correctness: F1 computed from the judge's item-by-item comparison with the reference
Judge calibration: agreement between each judge score >= 0.5 and deterministic answer F1 >= 0.5,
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
from ..explain import citations, compose_answer
from ..llm import LLM
from ..retrieval import RouterRetriever, VectorRetriever
from .scoring import label_names, score_answer

GEN_SYSTEM = ("You answer questions using ONLY the provided context. List every matching entity by its "
              "exact name. If the context is insufficient, say 'insufficient evidence'. Be concise.")
RUBRIC_PROMPT = """Compare an answer with the reference list, item by item.

Reference items:
{reference}

Answer:
{answer}

Return JSON: {{"found": [reference items that the answer states], "extra": [items the answer states that are
not in the reference list]}}"""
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
        parts.append("The graph database returned these entities as the matches for the question; "
                     "list every one of them: " + "; ".join(f"{i.name} ({i.label})" for i in res.items[:30]))
        cites = citations(graph, tenant, [i.id for i in res.items[:10]], per_entity=1)
        parts += [c["snippet"] for cs in cites.values() for c in cs]
    else:
        parts += [c.text for c in res.chunks]
    return "\n".join(f"- {p}" for p in parts)[:max_chars]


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


def parse_rubric(text: str, reference: list[str]) -> float:
    """F1 from the judge's found/extra lists. Unparseable output scores 0."""
    m = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        d = json.loads(m.group(0)) if m else {}
        found = {str(x).strip().lower() for x in d.get("found", [])}
        extra = {str(x).strip().lower() for x in d.get("extra", [])}
    except (json.JSONDecodeError, TypeError, AttributeError):
        return 0.0
    want = {r.lower() for r in reference}
    hits = len(found & want)
    wrong = len((extra | found) - want)
    if not hits:
        return 0.0
    precision, recall = hits / (hits + wrong), hits / len(want)
    return 2 * precision * recall / (precision + recall)


def cohen_kappa(a: list[bool], b: list[bool]) -> float:
    n = len(a)
    if not n:
        return 0.0
    po = sum(x == y for x, y in zip(a, b, strict=True)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return 1.0 if pe == 1 else (po - pe) / (1 - pe)


def composed_answer(graph: Graph, tenant: str, res) -> str:
    if not res.items:
        return "Insufficient evidence in the knowledge graph to answer this question."
    cites = citations(graph, tenant, [i.id for i in res.items[:25]], per_entity=1)
    claims, n = [], 0
    for it in res.items[:25]:
        refs = [f"c{n + k + 1}" for k in range(len(cites.get(it.id, [])))]
        n += len(refs)
        claims.append({"text": f"{it.name} ({it.label})", "citation_ids": refs})
    return compose_answer(claims, len(res.items))


def run_llm_eval(graph: Graph, embedder: Embedder, datasets: list[Dataset], generator: LLM, judge: LLM,
                 per_category: int = 4) -> dict:
    rows = []
    sample = sample_questions(datasets, per_category)
    for ds, q in sample:
        gold_names = [ds.name_of(g) for g in q.gold]
        universe = label_names(ds, q.target_label)
        vector = VectorRetriever(graph, embedder, k=10)
        router = RouterRetriever(graph, embedder, ds.domain)
        for system, retriever in (("vector_rag", vector), ("graphrag_router", router),
                                  ("graphrag_composed", router)):
            t0 = time.perf_counter()
            res = retriever.retrieve(q.question, ds.tenant_id, q.target_label)
            ctx = context_for(graph, ds.tenant_id, res)
            if system == "graphrag_composed" and res.cypher:
                answer = composed_answer(graph, ds.tenant_id, res)
            else:
                answer = generator.complete(GEN_SYSTEM, f"Context:\n{ctx}\n\nQuestion: {q.question}\nAnswer:", 400)
            latency = (time.perf_counter() - t0) * 1000
            scores = parse_scores(judge.complete(JUDGE_SYSTEM, JUDGE_PROMPT.format(
                question=q.question, context=ctx, answer=answer, reference=", ".join(gold_names)), 300))
            rubric = parse_rubric(judge.complete(JUDGE_SYSTEM, RUBRIC_PROMPT.format(
                answer=answer, reference="\n".join(gold_names)), 600), gold_names)
            ctx_hits = score_answer(ctx, gold_names, universe, "")["answer_recall"]
            rows.append({
                "question_id": q.id, "domain": ds.domain, "category": q.category, "strategy": system,
                "question": q.question, "answer": answer[:3000], "reference": gold_names,
                "context_recall": ctx_hits,
                **score_answer(answer, gold_names, universe, q.question, ctx),
                **scores, "rubric_correctness": rubric, "latency_ms": latency,
            })
    return summarize_llm_eval(rows)


def summarize_llm_eval(rows: list[dict]) -> dict:
    keys = ("faithfulness", "answer_relevancy", "correctness", "rubric_correctness", "context_recall",
            "grounding", "answer_recall", "answer_precision", "answer_f1")
    by: dict[str, list[dict]] = defaultdict(list)
    by_cat: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        by[r["strategy"]].append(r)
        by_cat[f"{r['strategy']}|{r['category']}"].append(r)

    def agg(rs):
        return {k: round(statistics.fmean(r[k] for r in rs), 3) for k in keys} | {"n": len(rs)}

    truth = [r["answer_f1"] >= 0.5 for r in rows]

    def calibration(key: str) -> dict:
        judge = [r[key] >= 0.5 for r in rows]
        return {"agreement": round(sum(a == b for a, b in zip(judge, truth, strict=True)) / len(rows), 3)
                if rows else 0, "cohen_kappa": round(cohen_kappa(judge, truth), 3)}

    return {
        "overall": {s: agg(rs) for s, rs in by.items()},
        "by_category": {k: agg(rs) for k, rs in by_cat.items()},
        "judge_calibration": {
            **calibration("correctness"),
            "parse_rate": round(sum(r["parsed"] for r in rows) / len(rows), 3) if rows else 0,
        },
        "rubric_calibration": calibration("rubric_correctness"),
        "rows": rows,
    }


LABELS = {"vector_rag": "Vector RAG (baseline), LLM-written", "graphrag_router": "GraphRAG router, LLM-written",
          "graphrag_composed": "GraphRAG router, composed from graph rows"}


def render_llm_markdown(s: dict, meta: dict) -> str:
    L = ["# LLM answer evaluation: RAGAS-style metrics + LLM-as-judge", "",
         f"Generator `{meta['generator']}` · judge `{meta['judge']}` · Neo4j {meta.get('neo4j_version', '?')} · "
         f"embedder `{meta.get('embedder')}` · {sum(v['n'] for v in s['overall'].values())} answers", "",
         "| Answerer | n | Answer F1 | Answer precision | Answer recall | Grounding | Context recall | "
         "Faithfulness (judge) | Relevancy (judge) | Correctness (judge) |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    for k, v in s["overall"].items():
        L.append(f"| {LABELS.get(k, k)} | {v['n']} | {v['answer_f1']:.3f} | {v['answer_precision']:.3f} | "
                 f"{v['answer_recall']:.3f} | {v['grounding']:.3f} | {v['context_recall']:.3f} | "
                 f"{v['faithfulness']:.3f} | {v['answer_relevancy']:.3f} | {v['correctness']:.3f} |")
    L += ["", "## Answer F1 by category", "", "| Answerer | Category | n | Answer F1 | Context recall |",
          "|---|---|---|---|---|"]
    for k, v in sorted(s["by_category"].items()):
        st, cat = k.split("|")
        L.append(f"| {LABELS.get(st, st)} | {cat} | {v['n']} | {v['answer_f1']:.3f} | {v['context_recall']:.3f} |")
    c, r = s["judge_calibration"], s.get("rubric_calibration", {})
    L += ["", "## Judge calibration against ground truth", "",
          "Pass = judge score ≥ 0.5, truth = deterministic answer F1 ≥ 0.5.", "",
          "| Judge method | Agreement | Cohen's κ |", "|---|---|---|",
          f"| Holistic 0-1 score | {c['agreement']} | {c['cohen_kappa']} |",
          f"| Item-by-item rubric | {r.get('agreement')} | {r.get('cohen_kappa')} |", "",
          f"Judge JSON parse rate: {c['parse_rate']}", "",
          "Answer F1, grounding and context recall are deterministic (generator entity names in text). "
          "Faithfulness, relevancy and correctness come from a small open model so the run needs no API key.", ""]
    return "\n".join(L)
