# ADR 0001: Native Neo4j retrieval core; frameworks as adapters

**Status:** accepted

**Context.** LangChain, LlamaIndex and neo4j-graphrag each ship GraphRAG components. Building
three parallel engines triples the code that must be tested and benchmarked, and the results
stop being comparable.

**Decision.** Retrieval is implemented once, in plain Cypher through the official driver
(`retrieval/`). `adapters.py` exposes the same retrievers as a LangChain `BaseRetriever` and a
LlamaIndex `BaseRetriever`; LangGraph only orchestrates (plan → retrieve → ground-check → answer).
LLM-based KG construction uses the official `neo4j-graphrag` `SimpleKGPipeline`.

**Consequences.** One benchmark covers every integration. Framework upgrades cannot change retrieval
quality. Customers can adopt any framework without re-platforming.
