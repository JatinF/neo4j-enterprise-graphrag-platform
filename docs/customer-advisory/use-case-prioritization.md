# Use-case prioritisation: business value vs implementation complexity

Score each candidate use case 1-5 on both axes and plot it. Start with the **quick wins** quadrant;
fund **strategic bets** after a quick win proves the platform.

## Scoring

**Business value** (average):
- Size of the measurable outcome (hours, losses, revenue)
- Executive sponsorship and urgency
- Share of questions that are relational / multi-hop (where GraphRAG beats RAG)
- Reuse: entities shared with other use cases

**Implementation complexity** (average):
- Number of sources and identity quality (entity resolution effort)
- Unstructured share needing LLM extraction
- Security / regulatory constraints
- Integration into the user's workflow

## Matrix

```
 Value
  5 │  Strategic bets          Quick wins ★
    │  (high value, high      (high value, low
    │   complexity)            complexity)
  3 ├────────────────────────┼─────────────────
    │  Avoid                   Fill-ins
    │                          (low value, low complexity)
  1 └────────────────────────┴───────────────── Complexity (inverted: 5 = simple)
     1                       3                 5
```

## Worked example (synthetic)

| Use case | Value | Complexity (5 = simple) | Quadrant |
|---|---|---|---|
| AML: indirect exposure to flagged transactions | 5 | 4 | Quick win (graph structure already in core banking data) |
| KYC: ultimate beneficial owners | 5 | 3 | Quick win / strategic (registry data quality) |
| Research evidence: conflicting findings | 4 | 2 | Strategic bet (heavy document extraction) |
| Policy-to-product governance lookup | 2 | 5 | Fill-in |
| Enterprise-wide "ask anything" chatbot | 3 | 1 | Avoid as a first project |

## Output
A ranked backlog with the first PoC use case, its question set owner, and the data sources it needs.
