"""Three-year total cost of ownership for a GraphRAG deployment.

All defaults are ILLUSTRATIVE placeholders (see assumptions.md), not vendor list prices.
Replace them with the customer's quotes before using the output in a proposal.

    python business-value/tco_calculator.py                       # defaults
    python business-value/tco_calculator.py --config my.json      # override any field
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass, field, fields


@dataclass
class DeploymentOption:
    name: str
    licence_or_service_per_year: float      # Neo4j Enterprise subscription or AuraDB service fee
    infrastructure_per_year: float          # compute, storage, network, backups (0 if fully managed)
    ops_fte: float                          # FTE effort to operate the database tier
    implementation_one_time: float          # build: modelling, pipelines, integration, security review


@dataclass
class TCOInputs:
    years: int = 3
    fte_cost_per_year: float = 160_000
    queries_per_month: int = 50_000
    llm_input_tokens_per_query: int = 3_000
    llm_output_tokens_per_query: int = 400
    llm_price_per_million_input: float = 3.0
    llm_price_per_million_output: float = 15.0
    embedding_cost_per_year: float = 2_000
    app_hosting_per_year: float = 24_000      # API, UI, workers, observability
    annual_cost_growth: float = 0.05
    options: list[DeploymentOption] = field(default_factory=lambda: [
        DeploymentOption("AuraDB (managed)", 90_000, 0, 0.1, 150_000),
        DeploymentOption("Self-managed Enterprise on Kubernetes", 75_000, 45_000, 0.5, 180_000),
    ])


def llm_cost_per_year(i: TCOInputs) -> float:
    q = i.queries_per_month * 12
    return q * (i.llm_input_tokens_per_query * i.llm_price_per_million_input
                + i.llm_output_tokens_per_query * i.llm_price_per_million_output) / 1_000_000


def tco(i: TCOInputs, o: DeploymentOption) -> dict:
    yearly = []
    for y in range(i.years):
        g = (1 + i.annual_cost_growth) ** y
        run = (o.licence_or_service_per_year + o.infrastructure_per_year + o.ops_fte * i.fte_cost_per_year
               + llm_cost_per_year(i) + i.embedding_cost_per_year + i.app_hosting_per_year) * g
        yearly.append(round(run + (o.implementation_one_time if y == 0 else 0), 2))
    total = sum(yearly)
    return {"option": o.name, "yearly": yearly, "total": round(total, 2),
            "cost_per_1k_queries": round(total / (i.queries_per_month * 12 * i.years) * 1000, 2),
            "llm_share": round(llm_cost_per_year(i) * i.years / total, 3)}


def load(path: str | None) -> TCOInputs:
    i = TCOInputs()
    if not path:
        return i
    with open(path, encoding="utf-8") as f:
        cfg = json.load(f)
    for fl in fields(TCOInputs):
        if fl.name in cfg and fl.name != "options":
            setattr(i, fl.name, cfg[fl.name])
    if "options" in cfg:
        i.options = [DeploymentOption(**o) for o in cfg["options"]]
    return i


def report(i: TCOInputs) -> str:
    lines = [f"{i.years}-year TCO (illustrative inputs; see assumptions.md)", "",
             f"LLM cost per year: {llm_cost_per_year(i):,.0f}", "",
             f"{'Option':45} {'Total':>14} {'per 1k queries':>16} {'LLM share':>10}"]
    for o in i.options:
        r = tco(i, o)
        lines.append(f"{r['option']:45} {r['total']:>14,.0f} {r['cost_per_1k_queries']:>16,.2f} "
                     f"{r['llm_share']:>10.1%}")
    return "\n".join(lines)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    inputs = load(a.config)
    print(json.dumps([tco(inputs, o) for o in inputs.options], indent=2) if a.json else report(inputs))
    if a.json:
        print(json.dumps(asdict(inputs), indent=2))
