# ADR 0003: Deterministic, reproducible benchmark

**Decision.** The default benchmark uses a hashing embedder and no LLM, so CI produces identical
numbers on every run with no API keys. Gold answers come from generator ground truth rather than
LLM judges. LLM-generated Cypher, sentence-transformer embeddings and RAGAS / LLM-as-judge answer
metrics are opt-in (`EMBED_PROVIDER`, `LLM_PROVIDER`) and reported separately.

**Consequence.** The vector baseline uses a lexical-quality embedder; with a neural embedder its
single-hop scores rise. The structural gap on multi-hop and aggregation questions comes from
top-k context limits, not embedding quality, which is the point the benchmark demonstrates.
