import json
import re
from pathlib import Path

from graphrag_platform.telemetry import Counter, Histogram, init_tracing, span

ROOT = Path(__file__).resolve().parents[2]


def test_histogram_prometheus_format():
    h = Histogram("x_ms", "help")
    for v in (3, 30, 3000):
        h.observe(v, strategy="router")
    out = "\n".join(h.render())
    assert 'x_ms_bucket{strategy="router",le="5"} 1' in out
    assert 'x_ms_bucket{strategy="router",le="+Inf"} 3' in out and 'x_ms_count{strategy="router"} 3' in out
    c = Counter("c_total", "h")
    c.inc(code="WRITE_CLAUSE")
    assert 'c_total{code="WRITE_CLAUSE"} 1' in "\n".join(c.render())


def test_tracing_noop_without_endpoint(monkeypatch):
    monkeypatch.delenv("OTEL_EXPORTER_OTLP_ENDPOINT", raising=False)
    assert init_tracing() is False
    with span("x", a=1) as s:
        assert s is None


def test_dashboard_queries_reference_exported_metrics():
    d = json.loads((ROOT / "observability/grafana/dashboards/graphrag-overview.json").read_text())
    exported = {"graphrag_queries_total", "graphrag_query_latency_ms_bucket", "graphrag_guardrail_blocks_total",
                "graphrag_ungrounded_answers_total", "graphrag_access_denied_total", "graphrag_uptime_seconds"}
    for p in d["panels"]:
        names = set(re.findall(r"(graphrag_\w+)", p["targets"][0]["expr"]))
        assert names <= exported, (p["title"], names - exported)
    alerts = (ROOT / "observability/prometheus/alerts.yml").read_text()
    assert set(re.findall(r"(graphrag_\w+)", alerts)) <= exported


def test_metrics_endpoint_exposes_histogram(monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    from graphrag_platform.api import main

    monkeypatch.setenv("AUDIT_LOG_PATH", str(tmp_path / "a.jsonl"))
    txt = TestClient(main.app).get("/metrics").text
    assert "# TYPE graphrag_query_latency_ms histogram" in txt and "graphrag_uptime_seconds" in txt
