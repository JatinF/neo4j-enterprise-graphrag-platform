import importlib.util
import sys
from pathlib import Path

BV = Path(__file__).resolve().parents[2] / "business-value"
sys.path.insert(0, str(BV))


def _mod(name):
    spec = importlib.util.spec_from_file_location(name, BV / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


tco_m, roi_m = _mod("tco_calculator"), _mod("roi_calculator")


def test_llm_cost_formula():
    i = tco_m.TCOInputs(queries_per_month=1000, llm_input_tokens_per_query=1000, llm_output_tokens_per_query=0,
                        llm_price_per_million_input=1.0)
    assert tco_m.llm_cost_per_year(i) == 12.0


def test_tco_includes_one_time_cost_and_growth():
    i = tco_m.TCOInputs(annual_cost_growth=0.0)
    o = tco_m.DeploymentOption("x", 10, 0, 0, 100)
    r = tco_m.tco(i, o)
    run = 10 + tco_m.llm_cost_per_year(i) + i.embedding_cost_per_year + i.app_hosting_per_year
    assert r["yearly"][0] == round(run + 100, 2) and r["yearly"][1] == round(run, 2)
    assert r["total"] == round(sum(r["yearly"]), 2)


def test_roi_math_and_payback():
    r = roi_m.ROIInputs(analysts=10, tasks_per_analyst_per_year=100, hours_per_task_before=2,
                        hours_per_task_after=1, adoption_rate=1.0, loaded_hourly_cost=100,
                        annual_loss_avoided=0)
    assert roi_m.annual_benefit(r)["productivity"] == 100_000
    res = roi_m.roi(r)
    assert res["roi_pct"] < 0 and res["payback_months"] is None  # small team does not pay back
    big = roi_m.load(None, "finance")
    out = roi_m.roi(big)
    assert out["roi_pct"] > 0 and 0 < out["payback_months"] <= 36


def test_sensitivity_is_monotonic():
    s = dict(roi_m.sensitivity(roi_m.load(None, "healthcare")))
    assert s["half the time saving"] < s["base case"] and s["no risk benefit"] < s["base case"]


def test_payback_months():
    assert roi_m.payback_months([120, 120], [100 + 0, 0], 100) == 10.0
    assert roi_m.payback_months([0, 0], [10, 10], 0) is None
