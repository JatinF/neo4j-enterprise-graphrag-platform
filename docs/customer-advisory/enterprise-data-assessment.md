# Enterprise data assessment

Run per candidate source during discovery. The output feeds `graph-readiness-assessment.md` and the
ingestion design.

## 1. Source inventory

| Source | Type (table/API/document store) | Owner | Volume | Refresh | Sensitivity | Access route |
|---|---|---|---|---|---|---|
| | | | | | | |

## 2. Entity and identity profile (per entity type)

| Check | Question | Measure |
|---|---|---|
| Key coverage | Share of records with a stable identifier | % non-null, % unique |
| Cross-source key | Can records be joined across sources without fuzzy matching? | % matched on exact key |
| Duplication | Estimated duplicates within a source | Sample 200, label duplicates |
| Name quality | Variants, abbreviations, transliterations | Distinct names per key |
| Temporal validity | Are relationships time-bound (ownership %, employment dates)? | Presence of valid-from/to |

Entity resolution effort is the single biggest driver of graph quality. Measure it on a labelled
sample using `resolution.make_noisy_records`/`pairwise_prf` as the harness, before committing to scope.

## 3. Relationship profile
- Which relationships exist explicitly (foreign keys, ownership tables)?
- Which exist only in text (contracts, reports) and need LLM extraction? Estimate extraction cost:
  chunks × tokens × price (see `business-value/tco_calculator.py`).
- Expected degree distribution: supernodes (e.g. a default counterparty linked to millions of
  transactions) need modelling decisions (intermediate nodes, filtering) before load.

## 4. Document profile
| Check | Measure |
|---|---|
| Machine-readable text | % documents with extractable text vs scans needing OCR |
| Structure | Headings/tables usable for chunking? |
| Language | Languages present; embedding model coverage |
| Entity mention density | Mentions per 1k tokens on a sample |

## 5. Governance
- Classification per field (public/internal/restricted) → `sensitivity` property and RBAC rules.
- Residency and retention constraints, legal basis for processing, and whether LLM providers may see the data.

## 6. Scoring
Rate each source **Ready / Needs work / Blocked** on identity, access, quality and governance. Start the
PoC with at least one *Ready* structured source and one *Ready* document set.
