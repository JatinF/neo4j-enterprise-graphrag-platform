"""OpenTelemetry tracing and Prometheus metrics.

Tracing activates when OTEL_EXPORTER_OTLP_ENDPOINT is set and the `observability` extra is installed;
otherwise every helper is a no-op, so the core platform has no hard dependency on OTel.
"""

from __future__ import annotations

import os
import threading
import time
from collections import defaultdict
from contextlib import contextmanager

_tracer = None
BUCKETS = (5, 10, 25, 50, 100, 250, 500, 1000, 2500, 5000, 10000)


def init_tracing(app=None, service_name: str = "graphrag-api") -> bool:
    global _tracer
    if not os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT"):
        return False
    try:
        from opentelemetry import trace
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
        from opentelemetry.sdk.resources import Resource
        from opentelemetry.sdk.trace import TracerProvider
        from opentelemetry.sdk.trace.export import BatchSpanProcessor
    except ImportError:
        return False
    provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provider)
    _tracer = trace.get_tracer("graphrag_platform")
    if app is not None:
        try:
            from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor

            FastAPIInstrumentor.instrument_app(app)
        except ImportError:
            pass
    return True


@contextmanager
def span(name: str, **attrs):
    if _tracer is None:
        yield None
        return
    with _tracer.start_as_current_span(name) as s:
        for k, v in attrs.items():
            if v is not None:
                s.set_attribute(k, v if isinstance(v, (str, int, float, bool)) else str(v))
        yield s


class Histogram:
    """Minimal Prometheus histogram (no client library needed)."""

    def __init__(self, name: str, help_: str):
        self.name, self.help = name, help_
        self._lock = threading.Lock()
        self._b: dict[tuple, list[int]] = defaultdict(lambda: [0] * len(BUCKETS))
        self._sum: dict[tuple, float] = defaultdict(float)
        self._count: dict[tuple, int] = defaultdict(int)

    def observe(self, value_ms: float, **labels: str) -> None:
        key = tuple(sorted(labels.items()))
        with self._lock:
            for i, b in enumerate(BUCKETS):
                if value_ms <= b:
                    self._b[key][i] += 1
            self._sum[key] += value_ms
            self._count[key] += 1

    def render(self) -> list[str]:
        out = [f"# HELP {self.name} {self.help}", f"# TYPE {self.name} histogram"]
        with self._lock:
            for key, counts in self._b.items():
                lbl = ",".join(f'{k}="{v}"' for k, v in key)
                sep = "," if lbl else ""
                for b, c in zip(BUCKETS, counts, strict=True):
                    out.append(f'{self.name}_bucket{{{lbl}{sep}le="{b}"}} {c}')
                out.append(f'{self.name}_bucket{{{lbl}{sep}le="+Inf"}} {self._count[key]}')
                out.append(f"{self.name}_sum{{{lbl}}} {self._sum[key]:.3f}")
                out.append(f"{self.name}_count{{{lbl}}} {self._count[key]}")
        return out


class Counter:
    def __init__(self, name: str, help_: str):
        self.name, self.help = name, help_
        self._lock = threading.Lock()
        self._v: dict[tuple, float] = defaultdict(float)

    def inc(self, amount: float = 1, **labels: str) -> None:
        with self._lock:
            self._v[tuple(sorted(labels.items()))] += amount

    def render(self) -> list[str]:
        out = [f"# HELP {self.name} {self.help}", f"# TYPE {self.name} counter"]
        with self._lock:
            for key, v in self._v.items():
                lbl = ",".join(f'{k}="{val}"' for k, val in key)
                out.append(f"{self.name}{{{lbl}}} {v}")
        return out


QUERY_LATENCY = Histogram("graphrag_query_latency_ms", "End-to-end /v1/query latency in milliseconds")
QUERIES = Counter("graphrag_queries_total", "Queries by strategy and outcome")
GUARDRAIL_BLOCKS = Counter("graphrag_guardrail_blocks_total", "Generated Cypher rejected by guardrails")
GROUNDING_FAILURES = Counter("graphrag_ungrounded_answers_total", "Answers with groundedness below 1")
AUTH_DENIED = Counter("graphrag_access_denied_total", "Requests denied by RBAC")
START = time.time()


def render_all() -> str:
    lines = ["# TYPE graphrag_uptime_seconds gauge", f"graphrag_uptime_seconds {time.time() - START:.0f}"]
    for m in (QUERY_LATENCY, QUERIES, GUARDRAIL_BLOCKS, GROUNDING_FAILURES, AUTH_DENIED):
        lines += m.render()
    return "\n".join(lines) + "\n"
