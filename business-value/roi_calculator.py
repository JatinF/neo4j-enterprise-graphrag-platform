"""ROI for a GraphRAG use case: analyst time saved + losses avoided vs total cost of ownership.

Benefit drivers are the ones a customer can measure in a PoC (see docs/playbooks/poc-success-criteria.md):
time per investigation before/after, investigations per year, and the value of issues found earlier.
Defaults are ILLUSTRATIVE (see assumptions.md).

    python business-value/roi_calculator.py --use-case finance
    python business-value/roi_calculator.py --config my.json
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict, dataclass, fields
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from tco_calculator import TCOInputs, tco  # noqa: E402


@dataclass
class ROIInputs:
    use_case: str = "finance"
    analysts: int = 40
    loaded_hourly_cost: float = 85.0
    tasks_per_analyst_per_year: int = 600          # investigations / research questions
    hours_per_task_before: float = 2.5
    hours_per_task_after: float = 2.0              # measure in the PoC; do not assume
    adoption_rate: float = 0.6                     # share of tasks that actually use the platform
    ramp_year1: float = 0.5                        # benefit realised in year 1
    annual_loss_avoided: float = 300_000           # e.g. earlier detection of risk networks
    loss_avoided_confidence: float = 0.5           # haircut on the hardest-to-prove benefit
    discount_rate: float = 0.08
    years: int = 3
    tco_option_index: int = 0


PRESETS = {
    "finance": ROIInputs(),
    "healthcare": ROIInputs(use_case="healthcare", analysts=25, loaded_hourly_cost=95.0,
                            tasks_per_analyst_per_year=400, hours_per_task_before=4.0, hours_per_task_after=3.2,
                            annual_loss_avoided=150_000, loss_avoided_confidence=0.4),
}


def annual_benefit(r: ROIInputs) -> dict:
    hours = r.analysts * r.tasks_per_analyst_per_year * r.adoption_rate * (
        r.hours_per_task_before - r.hours_per_task_after)
    productivity = hours * r.loaded_hourly_cost
    risk = r.annual_loss_avoided * r.loss_avoided_confidence
    return {"hours_saved": round(hours), "productivity": round(productivity, 2), "risk": round(risk, 2),
            "total": round(productivity + risk, 2)}


def roi(r: ROIInputs, t: TCOInputs | None = None) -> dict:
    t = t or TCOInputs(years=r.years)
    cost = tco(t, t.options[r.tco_option_index])
    b = annual_benefit(r)
    benefits = [b["total"] * (r.ramp_year1 if y == 0 else 1.0) for y in range(r.years)]
    net = [bv - cv for bv, cv in zip(benefits, cost["yearly"], strict=True)]
    npv = sum(n / (1 + r.discount_rate) ** (y + 1) for y, n in enumerate(net))
    payback = payback_months(benefits, cost["yearly"], t.options[r.tco_option_index].implementation_one_time)
    return {"use_case": r.use_case, "option": cost["option"], "annual_benefit": b,
            "benefits": [round(x) for x in benefits], "costs": cost["yearly"], "net": [round(x) for x in net],
            "npv": round(npv), "roi_pct": round(100 * (sum(benefits) - cost["total"]) / cost["total"], 1),
            "payback_months": payback}


def payback_months(benefits: list[float], costs: list[float], one_time: float) -> float | None:
    """Month in which cumulative benefit first covers cumulative cost (one-time cost paid up front,
    running costs and benefits spread evenly across each year's months)."""
    cum = -one_time
    for y, (b, c) in enumerate(zip(benefits, costs, strict=True)):
        running = c - (one_time if y == 0 else 0)
        monthly = (b - running) / 12
        for m in range(12):
            cum += monthly
            if cum >= 0:
                return float(12 * y + m + 1)
    return None


def load(path: str | None, use_case: str) -> ROIInputs:
    r = ROIInputs(**asdict(PRESETS[use_case]))
    if path:
        with open(path, encoding="utf-8") as f:
            cfg = json.load(f)
        for fl in fields(ROIInputs):
            if fl.name in cfg:
                setattr(r, fl.name, cfg[fl.name])
    return r


def sensitivity(r: ROIInputs) -> list[tuple[str, float]]:
    """ROI% when the after-state time saving is only half / the risk benefit is zero."""
    half = ROIInputs(**{**asdict(r), "hours_per_task_after": (r.hours_per_task_before + r.hours_per_task_after) / 2})
    no_risk = ROIInputs(**{**asdict(r), "annual_loss_avoided": 0})
    return [("base case", roi(r)["roi_pct"]), ("half the time saving", roi(half)["roi_pct"]),
            ("no risk benefit", roi(no_risk)["roi_pct"])]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--use-case", choices=sorted(PRESETS), default="finance")
    ap.add_argument("--config")
    a = ap.parse_args()
    inputs = load(a.config, a.use_case)
    res = roi(inputs)
    print(json.dumps(res, indent=2))
    print("\nSensitivity (ROI %):")
    for name, v in sensitivity(inputs):
        print(f"  {name:22} {v:>8.1f}")
