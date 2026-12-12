"""Small JSON + Markdown report shared by the resilience and CDC tests."""

from __future__ import annotations

import json
import time
from datetime import UTC, datetime
from pathlib import Path


class Report:
    def __init__(self, name: str, title: str, scope: str):
        self.name, self.title, self.scope = name, title, scope
        self.checks: list[dict] = []
        self.metrics: dict = {}

    def check(self, name: str, ok: bool, detail: str) -> None:
        self.checks.append({"check": name, "ok": bool(ok), "detail": detail})
        print(f"[{'pass' if ok else 'FAIL'}] {name}: {detail}", flush=True)

    @property
    def passed(self) -> bool:
        return bool(self.checks) and all(c["ok"] for c in self.checks)

    def write(self, out: str = "results/resilience") -> None:
        d = Path(out)
        d.mkdir(parents=True, exist_ok=True)
        now = datetime.now(UTC).isoformat()
        (d / f"{self.name}.json").write_text(json.dumps(
            {"title": self.title, "scope": self.scope, "generated_at": now, "passed": self.passed,
             "metrics": self.metrics, "checks": self.checks}, indent=2), encoding="utf-8")
        lines = [f"# {self.title}", "", f"Generated {now}", "", self.scope, "",
                 "| Check | Result | Detail |", "|---|---|---|"]
        lines += [f"| {c['check']} | {'pass' if c['ok'] else 'FAIL'} | {c['detail']} |" for c in self.checks]
        if self.metrics:
            lines += ["", "| Measurement | Value |", "|---|---|"]
            lines += [f"| {k} | {v} |" for k, v in self.metrics.items()]
        (d / f"{self.name}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def wait_for(fn, timeout: float, interval: float = 2.0, what: str = "condition"):
    """Poll fn until it returns a truthy value; exceptions count as not ready."""
    end, last = time.monotonic() + timeout, None
    while time.monotonic() < end:
        try:
            value = fn()
            if value:
                return value
        except Exception as e:  # not ready yet
            last = e
        time.sleep(interval)
    raise TimeoutError(f"timed out after {timeout}s waiting for {what}: {last}")
