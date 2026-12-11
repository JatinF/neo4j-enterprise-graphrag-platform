# Field observations

Observations from building and measuring this reference implementation, written the way a solutions
architect reports back to product teams: observed behaviour, evidence and customer impact.

| # | Observation | Evidence | Impact |
|---|---|---|---|
| F1 | Entity linking is the hidden failure point of GraphRAG. Full-text top-k dropped the right entity when generic words ("medication", "account") matched hundreds of names | Fix: exact n-gram lookup on the composite `(tenant_id, canonical_name)` index (`retrieval/linking.py`) | Wrong or empty multi-hop answers that look like retrieval failures |
| F2 | Reproducibility traps: Python set ordering made two processes build different graphs | Cross-process determinism test (`test_generators_deterministic_across_processes`) | Benchmark numbers that cannot be reproduced; credibility loss in PoCs |
| F3 | Template Text2Cypher is exact but brittle to wording; LLM generation generalises but with lower accuracy | `results/unseen-question-evaluation`, `benchmarks/llm_generated_cypher` | Customers need a hybrid: templates for top intents, LLM for long tail |
| F4 | Guardrails must be layered: regex alone misses plan-level issues, plan checks alone miss intent | Static checks + EXPLAIN operator checks (`guardrails.py`) | Security reviews ask for both |
| F5 | Some "obvious" Cypher rewrites gave no gain on Neo4j 5 (COUNT {} vs pattern comprehension; var-length vs hand-written hops) | `results/latest/profile.md` cases 5-6 | Optimisation advice must be measured, not folklore |
| F6 | Neural embeddings improved vector RAG overall but not multi-hop | `results/neural/summary.md` (multi-hop F1 0.20) | Customers over-invest in embedding tuning for relational questions |
| F7 | Small open models write complete-context answers poorly; judges need calibration | `results/llm_judge` (κ 0.49) | Evaluation programs must report judge agreement |
