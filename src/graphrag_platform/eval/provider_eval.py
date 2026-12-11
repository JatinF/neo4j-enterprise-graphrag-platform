"""Multi-provider LLM comparison on LLM-generated Cypher (templates off, leave-one-intent-out).

Providers are given as `provider:model`. Hosted providers run only when their API key is present;
skipped providers are listed in the report, never silently dropped.
"""

from __future__ import annotations

from ..datagen.base import Dataset
from ..db import Graph
from ..llm import get_llm, provider_available
from .cypher_eval import run_cypher_eval


def parse_providers(spec: str) -> list[tuple[str, str]]:
    out = []
    for item in [s.strip() for s in spec.split(",") if s.strip()]:
        provider, _, model = item.partition(":")
        if not model:
            raise ValueError(f"expected provider:model, got {item!r}")
        out.append((provider, model))
    return out


def run_provider_eval(graph: Graph, datasets: list[Dataset], providers: list[tuple[str, str]],
                      per_category: int = 2) -> dict:
    results, skipped = {}, []
    for provider, model in providers:
        name = f"{provider}:{model}"
        if not provider_available(provider):
            skipped.append({"provider": name, "reason": "API key not configured"})
            continue
        try:
            s = run_cypher_eval(graph, datasets, get_llm(provider, model), per_category)
        except Exception as e:  # provider outage etc. is reported
            skipped.append({"provider": name, "reason": f"{type(e).__name__}: {e}"[:200]})
            continue
        results[name] = s
    return {"results": results, "skipped": skipped}


def render_provider_markdown(r: dict, meta: dict) -> str:
    L = ["# Multi-provider LLM comparison: LLM-generated Cypher", "",
         f"Neo4j {meta.get('neo4j_version', '?')} · templates disabled · leave-one-intent-out few-shot · "
         "same guardrails and questions for every model", "",
         "| Model | Phrasing | n | Executed | First try | Guardrail blocks | F1 | Exact | p50 ms |",
         "|---|---|---|---|---|---|---|---|---|"]
    for name, s in r["results"].items():
        for ph, v in s["overall"].items():
            L.append(f"| `{name}` | {ph} | {v['n']} | {v['executed_rate']} | {v['first_try_rate']} | "
                     f"{v['guardrail_block_rate']} | {v['f1']} | {v['exact']} | {v['p50_ms']:.0f} |")
    if r["skipped"]:
        L += ["", "## Not run", ""] + [f"- `{s['provider']}`: {s['reason']}" for s in r["skipped"]]
        L += ["", "Add the provider key as a repository secret (`OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, "
              "`GEMINI_API_KEY`) and re-run the `evaluation` workflow to include hosted models."]
    return "\n".join(L) + "\n"
