# Frequently asked questions

**Do we need a graph if we already have vector search?**
Not for single-document lookups. For relationship questions (ownership chains, networks, cross-document
aggregation, conflicting evidence) vector top-k retrieval cannot return complete answers. In this
repo's benchmark, multi-hop F1 is 0.17-0.20 for vector RAG with either embedder, versus 1.00 for graph traversal.

**Does the LLM make up the answer?**
The LLM translates the question to Cypher or summarises results. The facts come from the graph, and
each claim carries a citation or evidence path. If nothing is found, the answer is "insufficient evidence".

**Can generated Cypher modify or delete data?**
No. Generated queries pass guardrails (write/admin clauses and procedures blocked, tenant filter
required, bounded paths, LIMIT), an EXPLAIN-plan check and run in read-only transactions. In Enterprise
deployments they also run as a read-only database role.

**How do you handle questions phrased differently from the templates?**
The router falls back to LLM-generated Cypher, then graph expansion, then hybrid RAG. See
`results/unseen-question-evaluation` and `benchmarks/llm_generated_cypher` for measured results.

**Can we keep data inside our network?**
Yes: self-managed Neo4j on Kubernetes plus local models via Ollama (`LLM_PROVIDER=ollama`). The
evaluation suite itself runs with no external API.

**AuraDB or self-managed?**
AuraDB for speed and lower operational effort; self-managed for on-prem, custom plugins or strict network
control. See `docs/playbooks/auradb-migration.md` and the TCO calculator.

**How big can the graph get?**
See `results/scalability`: latency per query type as the graph grows, and throughput under concurrency.
Size page cache to the store and vector index memory (`docs/reference-architectures`).

**What does it cost to run?**
Use `business-value/tco_calculator.py` with your quotes. LLM cost is usually a small share when top intents use templates.

**How do we know quality is not regressing?**
CI runs the benchmark, unseen-question evaluation, LLM evaluation and security evaluation on every change.
