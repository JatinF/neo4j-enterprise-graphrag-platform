# Neo4j Enterprise GraphRAG Platform

**Enterprise Knowledge Intelligence & Graph-Based Generative AI**: a reference implementation that
turns structured and unstructured enterprise data into an explainable knowledge graph on Neo4j, and
measures GraphRAG against conventional RAG on questions that need relationships, not just similar text.

> All data is synthetic. The healthcare use case is a **research-retrieval demonstration only**. It
> is not a clinical diagnosis or treatment system.

## Results

<!-- RESULTS:START -->
The benchmark runs in CI against a real Neo4j 5 Enterprise instance (APOC + GDS). See
[`results/latest/summary.md`](results/latest/summary.md).
<!-- RESULTS:END -->

Reproduce it yourself: `make up && make install && make seed && make bench`.

## What it demonstrates

| Capability | Implementation |
|---|---|
| Native Neo4j + Python driver | Managed transactions, read routing, timeouts, EXPLAIN/PROFILE (`db.py`) |
| Versioned schema | `cypher/migrations/V###__*.cypher`: composite identity, NODE KEY + type constraints (Enterprise/Aura), range, full-text and vector indexes |
| Ontology management | `ontology.py` → generated OWL + SHACL (`ontology/`), label/rel allow-list, Text2Cypher schema |
| KG construction | Batched idempotent `UNWIND`/`MERGE` writer; lexical graph (`Document`/`Chunk`/`NEXT`/`MENTIONS`); LLM extraction via official `neo4j-graphrag` `SimpleKGPipeline` |
| Entity resolution | Blocking → RapidFuzz + embedding + shared-neighbour scoring → connected components (GDS WCC in-graph) → APOC merge; P/R/F1 vs injected duplicates |
| Retrieval | R1 vector · R2 hybrid (vector + full-text, RRF) · R3 graph expansion · R4 Text2Cypher · R5 community/global search · R6 router |
| Text2Cypher guardrails | Write/admin clause and procedure deny, tenant scoping, bounded paths, LIMIT injection, EXPLAIN-plan checks, read-only execution, self-repair; 28-case red-team suite |
| APOC + GDS | PageRank, Leiden communities, community summaries + vector index; `apoc.refactor.mergeNodes` for ER |
| Frameworks | Same retrievers exposed to **LangChain** and **LlamaIndex**; **LangGraph** agent (plan → retrieve → ground-check → answer); parity tests |
| Explainability | Claim-level citations to source chunks, evidence subgraph, generated Cypher, groundedness score |
| Query performance | Six measured PROFILE before/after case studies (`graphrag profile`) |
| Benchmark | Precision / recall / F1 / exact / MRR / nDCG@10 / p50-p95 latency by strategy, category and domain |
| Security | JWT/OIDC-ready auth, 5 roles, Neo4j Enterprise RBAC script, property redaction, tenant isolation, append-only audit log |
| Delivery | FastAPI, React + Cytoscape.js UI, Docker Compose, Helm (official Neo4j chart), AuraDB profile, GitHub Actions |
| Customer enablement | [Implementation playbook](docs/playbooks/implementation-playbook.md), [reference architectures](docs/reference-architectures/README.md), [ADRs](docs/adr) |

## Use cases

**A. Healthcare research knowledge**: Conditions, Medications, Research Studies, Findings, Research
Documents, Providers, Organizations, Clinical Guidelines, Policies. Example questions: which studies
connect a medication to a condition, which organizations research it, what conflicting evidence
exists, which policies cite the same evidence as a guideline.

**B. Financial services risk intelligence**: Customers, Accounts, Transactions, Counterparties,
Organizations (multi-level ownership), Products, Risk Indicators and Alerts, Policies, Regulations,
Evidence Documents. Example questions: accounts directly or indirectly connected to a flagged
transaction, organizations sharing counterparties, customers connected through ownership chains,
policies governing a product, evidence behind an alert.

The generators inject the patterns on purpose (conflicting findings, ownership chains, shared
counterparties, flagged transactions) and record the ground truth, which becomes the benchmark's
gold answers.

## Architecture

```
React + Cytoscape.js ──▶ FastAPI (JWT · RBAC · audit · metrics)
                           ├─ ingestion: datagen/connectors → chunk → embed → MERGE → ER → GDS
                           ├─ retrieval: vector │ hybrid │ graph-expand │ Text2Cypher │ global │ router
                           └─ explain:  citations · evidence subgraph · Cypher
                                   ▼
             Neo4j 5 Community / Enterprise / AuraDB  (APOC · GDS · vector + full-text)
```

Details: [docs/architecture.md](docs/architecture.md).

## Quick start

```bash
cp .env.example .env
docker compose up -d neo4j            # Neo4j 5 Enterprise (eval licence) + APOC + GDS
pip install -e ".[dev]"
graphrag migrate                      # versioned constraints and indexes
graphrag seed                         # synthetic healthcare + finance graphs
graphrag enrich                       # GDS PageRank + Leiden + community summaries
graphrag benchmark                    # writes results/latest/
graphrag ask finance "Which policies govern the Current Account product?"
uvicorn graphrag_platform.api.main:app --reload    # API on :8000
cd ui && npm install && npm run dev                # UI on :5173
graphrag token --role analyst                      # JWT for the UI / API
```

AuraDB: copy `.env.aura.example`. Community edition: use `neo4j:5-community` and `NEO4J_EDITION=community`
(the Enterprise-only migration is skipped automatically). LLM answers and LLM-generated Cypher:
`LLM_PROVIDER=anthropic|openai|ollama`.

## API

| Endpoint | Purpose |
|---|---|
| `POST /v1/query` | Answer with citations, evidence subgraph and Cypher (`strategy`: auto, text2cypher, graph_expand, hybrid, vector) |
| `POST /v1/cypher/generate` | Text2Cypher preview (template or LLM prompt), not executed |
| `POST /v1/cypher/validate` | Run the guardrails on any Cypher |
| `GET /v1/graph/subgraph` | Evidence subgraph for ids |
| `GET /v1/entities/{domain}/{id}` | Entity with provenance and neighbours (role-redacted) |
| `GET /v1/ontology/{domain}` | Ontology and the Text2Cypher schema |
| `GET /v1/admin/audit` | Audit log (auditor/admin) |
| `GET /v1/eval/latest` | Latest benchmark summary |
| `GET /healthz` `/readyz` `/metrics` | Operations |

## Testing

- **Unit** (no database): guardrail red-team suite, template routing and binding for every generated
  question, ontology ↔ OWL sync, migrations, ER quality, metrics, API RBAC/redaction/audit, adapter parity.
- **Integration** (real Neo4j in CI): indexes online, duplicate identity rejected, idempotent re-ingest,
  tenant isolation, template plans safe, Text2Cypher exact on every generated question, cited answers,
  GraphRAG beats vector RAG on multi-hop.
- CI also runs the full benchmark and PROFILE case studies, and uploads them as artifacts.

## Honest limitations

- The default embedder is a deterministic hashing embedder, so the benchmark is reproducible without
  model downloads or keys. Set `EMBED_PROVIDER=sentence-transformers EMBED_DIM=768` for neural embeddings.
- R4 uses a curated template catalogue whose phrasing matches the generated questions, so treat it as
  an upper bound. LLM-generated Cypher (same guardrails) is enabled with `LLM_PROVIDER` and is not part
  of the default numbers.
- RAGAS / LLM-as-judge answer metrics need an LLM and are not in the default run. The default metrics
  are deterministic set metrics against ground truth.

## Repository layout

```
src/graphrag_platform/   core package (db, migrate, ontology, datagen, ingestion, resolution,
                         retrieval, guardrails, gds, explain, eval, security, adapters, perf, api)
cypher/                  migrations + Enterprise RBAC script
ontology/                generated OWL + SHACL
tests/                   unit + integration
ui/                      React + Cytoscape.js
deploy/helm/             Kubernetes chart
docs/                    architecture, ADRs, playbook, reference architectures
results/latest/          benchmark + PROFILE output from CI
```

MIT licensed.
