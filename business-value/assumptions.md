# Business-value assumptions

All defaults in `roi_calculator.py` and `tco_calculator.py` are **illustrative placeholders** for
modelling. They are not vendor prices or measured customer results. Replace every input with customer
data and written quotes before sharing numbers externally.

## Cost inputs (TCO)
| Input | Default | Source to replace it with |
|---|---|---|
| AuraDB service fee / year | 90,000 | Neo4j quote for the required tier and memory |
| Enterprise subscription / year (self-managed) | 75,000 | Neo4j quote |
| Infrastructure (self-managed) / year | 45,000 | Cloud bill estimate: 3 memory-optimised nodes, storage, backups |
| Ops effort | 0.1 FTE (Aura) / 0.5 FTE (self-managed) | Customer platform team estimate |
| FTE cost | 160,000 | Customer HR loaded rate |
| Implementation (one-time) | 150,000-180,000 | SOW for modelling, pipelines, security review |
| Queries / month | 50,000 | Users × questions/day × working days |
| Tokens per query | 3,000 in / 400 out | Measure from the PoC (prompt + context size) |
| LLM price per million tokens | 3 in / 15 out | Provider price sheet for the chosen model |
| Annual cost growth | 5 % | Customer finance policy |

## Benefit inputs (ROI)
| Input | Finance default | Healthcare default | How to measure |
|---|---|---|---|
| Analysts | 40 | 25 | Headcount in the target workflow |
| Tasks per analyst / year | 600 | 400 | Case management or ticket system |
| Hours per task before → after | 2.5 → 2.0 | 4.0 → 3.2 | Time-and-motion study with 10 users in the PoC |
| Adoption | 60 % | 60 % | Usage analytics after 3 months |
| Year-1 ramp | 50 % | 50 % | Rollout plan |
| Loss avoided / year | 300,000 at 50 % confidence | 150,000 at 40 % confidence | Historical incidents found late; agree a haircut with finance |
| Discount rate | 8 % | 8 % | Customer WACC |

## Method
- TCO = one-time implementation + yearly (licence/service + infrastructure + ops FTE + LLM + embeddings
  + app hosting), grown annually.
- Benefit = hours saved × loaded cost + loss avoided × confidence; year 1 scaled by ramp.
- ROI % = (Σ benefits − TCO) / TCO. NPV discounts yearly net flows. Payback is the month in which
  cumulative net flow turns positive (one-time cost up front, monthly flows within each year).
- Always show the sensitivity output (half the time saving, no risk benefit) next to the base case.
