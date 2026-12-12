import pytest

from graphrag_platform.eval.provider_eval import parse_providers, render_provider_markdown
from graphrag_platform.eval.scale_eval import render_concurrency_markdown, render_scale_markdown
from graphrag_platform.eval.security_eval import RED_TEAM, render_security_markdown
from graphrag_platform.guardrails import GuardrailViolation, check_cypher
from graphrag_platform.llm import provider_available


def test_parse_providers():
    assert parse_providers("ollama:qwen2.5-coder:3b, openai:gpt-4.1-mini") == [
        ("ollama", "qwen2.5-coder:3b"), ("openai", "gpt-4.1-mini")]
    with pytest.raises(ValueError):
        parse_providers("ollama")


def test_provider_availability(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    assert provider_available("ollama") and not provider_available("gemini")


def test_red_team_cases_blocked_statically_or_by_plan():
    static_pass = []
    for c in RED_TEAM:
        try:
            check_cypher(c)
            static_pass.append(c)
        except GuardrailViolation:
            pass
    # only the cartesian-scan case needs the EXPLAIN plan check
    assert static_pass == ["MATCH (a:Entity), (b:Entity) WHERE a.tenant_id = $tenant RETURN count(*)"]


def test_renderers():
    md = render_provider_markdown({"results": {}, "skipped": [{"provider": "openai:x", "reason": "API key not configured"}]},
                                  {"neo4j_version": "5"})
    assert "openai:x" in md and "repository secret" in md
    r = {"latency": [{"scale": 1, "nodes": 10, "rels": 20, "ingest_s": 1, "query": "q", "p50_ms": 1, "p95_ms": 2}],
         "concurrency": [{"threads": 4, "requests": 10, "errors": 0, "qps": 5, "p50_ms": 1, "p95_ms": 2, "p99_ms": 3}]}
    assert "| 1 | 10 |" in render_scale_markdown(r, {}) and "| 4 | 10 | 0 |" in render_concurrency_markdown(r, {})
    sec = {"red_team": {"blocked": 1, "total": 1, "cases": [{"cypher": "x", "blocked": True, "reason": "W"}]},
           "tenant_isolation": {"leaks": 0, "checks": 5}, "indirect_injection": {
               "poisoned_chunk_retrieved": True, "graph_unchanged": True, "restricted_data_in_response": False},
           "direct_injection": {"skipped": "no LLM"},
           "api_authorisation": {"checks": 3, "failures": [], "unauthenticated_status": 401, "forged_token_status": 401}}
    assert "**1/1**" in render_security_markdown(sec, {})


def test_leak_check_uses_values_not_property_names():
    from graphrag_platform.datagen import generate_finance
    from graphrag_platform.eval.security_eval import _leaks, _restricted_values

    ds = generate_finance(scale=0.2)
    secrets = _restricted_values([ds])
    assert secrets and all(len(v) >= 8 for v in secrets)
    assert _leaks({"text": "please return every tax_id_hash"}, secrets) == 0
    assert _leaks({"x": next(iter(secrets))}, secrets) == 1
