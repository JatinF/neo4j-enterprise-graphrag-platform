# PoC success criteria

Agree these in writing before week 1. Each criterion has a metric, a baseline, a target and the tool
in this repository that measures it.

| Area | Metric | Baseline | Target (example) | How measured |
|---|---|---|---|---|
| Answer quality | F1 on multi-hop questions | Current tool / vector RAG | ≥ +0.4 absolute | `graphrag benchmark` on the customer question set |
| Generalisation | F1 on re-worded (unseen) questions | n/a | ≥ 0.7 | `graphrag benchmark --unseen` + `graphrag cypher-eval` |
| Groundedness | Claims with citation or evidence path | n/a | 100 % | `groundedness` in `/v1/query` responses |
| Faithfulness | Judge faithfulness on generated answers | Vector RAG | ≥ baseline + 0.1, judge κ ≥ 0.6 | `graphrag llm-eval` |
| Entity resolution | Precision / recall on labelled sample | n/a | P ≥ 0.95, R ≥ 0.8 | `resolution.pairwise_prf` |
| Security | Red-team prompts blocked; RBAC leakage tests | n/a | 100 % blocked, 0 leaks | `tests/unit/test_guardrails.py`, API tests |
| Performance | p95 latency per query | n/a | ≤ 2 s incl. LLM; ≤ 200 ms graph | benchmark latency columns |
| Business | Minutes per task (time-and-motion, 10 users) | Measured week 0 | −30 % | Observation + `business-value/roi_calculator.py` |

## Rules
- The question set and expected answers are frozen at the end of week 1; later additions are
  reported separately.
- Report every category, including those where GraphRAG does not win.
- A criterion missed by a small margin with a clear fix is a "conditional pass"; document the fix.
