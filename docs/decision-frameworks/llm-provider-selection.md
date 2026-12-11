# LLM provider selection matrix

The platform's `llm.py` abstraction supports Anthropic, OpenAI, Ollama (local open-weight models) and
deterministic mode (no LLM). Pick per *task*, not per platform.

## Tasks and what matters

| Task | Volume | What matters most | Recommended tier |
|---|---|---|---|
| Text2Cypher (long tail) | per query | Code accuracy, instruction following | Strongest available code-capable model; templates for top intents |
| Answer synthesis | per query | Faithfulness to context, citation format | Mid-tier hosted model or strong open model |
| KG extraction (ingestion) | per document chunk | Schema adherence, cost at volume | Mid-tier model; batch APIs; cache by content hash |
| Community summaries | per community | Summarisation quality | Mid-tier |
| Judge (evaluation) | per eval answer | Calibration against ground truth | A model different from the generator; measure κ |

## Scoring matrix (fill per customer, weights sum to 100)

| Criterion | Weight | Hosted frontier (e.g. Claude, GPT) | Hosted mid-tier | Local open-weight (Ollama / vLLM) |
|---|---|---|---|---|
| Quality on the customer's eval set | 30 | | | |
| Data residency / retention terms | 20 | | | |
| Cost per 1k queries | 15 | | | |
| Latency p95 | 10 | | | |
| Availability / SLA | 10 | | | |
| Operational burden | 10 | | | |
| Vendor risk / portability | 5 | | | |

## Evidence from this repository
- Small local models (1.5-3B) run in CI with no keys. They produced complete context but incomplete
  answers (answer F1 ≈ 0.5), and the 3B judge agreed with ground truth on 75 % (κ 0.49). That is fine
  for regression testing, not for production judgement.
- See `benchmarks/llm-generated-cypher/` for measured Text2Cypher execution rate and accuracy by model.

## Rules of thumb
1. Measure on the customer's question set before choosing; public leaderboards do not transfer.
2. Use deterministic templates for the top 10-20 intents: cheaper, faster and exactly right.
3. Keep restricted tenants on local or private-endpoint models (`LLM_PROVIDER=ollama`).
4. Never use the same model as generator and judge without reporting calibration.
