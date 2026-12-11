# Neo4j Enterprise GraphRAG Platform

**Enterprise Knowledge Intelligence & Graph-Based Generative AI**: a reference implementation that
turns structured and unstructured enterprise data into an explainable knowledge graph on Neo4j, and
measures GraphRAG against conventional RAG on questions that need relationships, not just similar text.

> All data is synthetic. The healthcare use case is a **research-retrieval demonstration only**. It
> is not a clinical diagnosis or treatment system.

## Results

<!-- RESULTS:START -->
Measured in CI against **Neo4j 5.26 Enterprise** (APOC + GDS): 163 questions over two synthetic
graphs (~8.8k entities, ~26.6k relationships, ~1.4k documents). Gold answers are the generators'
injected ground truth. Full output: [`results/latest/summary.md`](results/latest/summary.md).

| Strategy | F1 overall | Multi-hop F1 | Aggregation F1 | Comparison F1 | Single-hop F1 | p95 ms |
|---|---|---|---|---|---|---|
| R1 Vector RAG (baseline) | 0.308 | 0.169 | 0.425 | 0.450 | 0.418 | 13.6 |
| R2 Hybrid RAG (vector + full-text) | 0.367 | 0.216 | 0.656 | 0.689 | 0.348 | 20.7 |
| R3 GraphRAG local expansion | 0.684 | 0.471 | 1.000 | 0.411 | 1.000 | 50.7 |
| R4 Text2Cypher (template catalogue)* | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 57.3 |
| **R6 GraphRAG router** | **1.000** | **1.000** | **1.000** | **1.000** | **1.000** | 19.3 |

\* Templates match the generated question phrasing, so R4/R6 are an **upper bound** for
LLM-generated Cypher (see [limitations](#honest-limitations)). The structural finding holds either way:
top-k context caps vector RAG on multi-hop questions (F1 0.17), and graph traversal removes that cap.

**Query optimisation** ([`results/latest/profile.md`](results/latest/profile.md)): index-anchored
lookups and typed, directed traversals cut db hits by **2,450× to 6,300×** in three case studies. Two
attempted rewrites showed **no gain** and are reported as negative results.

**Entity resolution**: precision 1.00 / recall 0.68 at threshold 0.85, and 0.67 / 0.90 at 0.75 over
1,222 records with injected variants. Grey-zone pairs go to human review.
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

```mermaid
flowchart LR
  subgraph Clients["👤 Clients"]
    UI["React + Cytoscape.js<br/>chat · evidence graph · Cypher inspector"]
    CLI["graphrag CLI<br/>migrate · seed · enrich · benchmark"]
    EXT["LangChain / LlamaIndex apps"]
  end

  subgraph API["⚙️ FastAPI service"]
    direction TB
    AUTH["AuthN JWT / OIDC<br/>RBAC · 5 roles"]
    ROUTER{{"R6 Router / LangGraph agent<br/>plan → retrieve → ground-check → answer"}}
    subgraph RET["Retrieval layer (one engine)"]
      R1["R1 Vector"]
      R2["R2 Hybrid<br/>vector + full-text · RRF"]
      R3["R3 Graph expansion<br/>entity-linked local search"]
      R4["R4 Text2Cypher<br/>templates + LLM"]
      R5["R5 Global<br/>community summaries"]
    end
    GUARD["🛡️ Guardrails<br/>deny writes/procs · $tenant scope<br/>bounded paths · LIMIT · EXPLAIN check"]
    EXPL["Explainability<br/>claim citations · evidence subgraph"]
    AUDIT[("Audit log<br/>append-only")]
  end

  subgraph ING["📥 Ingestion pipeline"]
    direction TB
    SRC["Sources<br/>PDF · CSV · JSON · SQL · APIs<br/>synthetic generators + ground truth"]
    CHUNK["Chunk · embed"]
    EXTR["Extract<br/>structured mapping · neo4j-graphrag SimpleKGPipeline"]
    ER["Entity resolution<br/>RapidFuzz + embeddings + graph context"]
    ONT["Ontology<br/>ontology.py → OWL · SHACL · schema"]
    SRC --> CHUNK --> EXTR --> ER
    ONT -. allow-list .-> EXTR
  end

  subgraph NEO["🟢 Neo4j 5 · Community / Enterprise / AuraDB"]
    direction TB
    DG[("Domain graph<br/>:Entity:Medication · :Entity:Account …")]
    LG[("Lexical graph<br/>Document · Chunk · MENTIONS")]
    IDX["Indexes<br/>composite range · full-text · vector"]
    GDS["GDS<br/>PageRank · Leiden · WCC"]
    APOC["APOC<br/>mergeNodes · path expansion"]
  end

  LLM["🤖 LLM providers<br/>Claude · OpenAI · Ollama (optional)"]
  EVAL["📊 Benchmark<br/>RAG vs GraphRAG · P/R/F1 · MRR · nDCG"]

  UI & EXT --> AUTH --> ROUTER
  CLI --> ING
  ROUTER --> R1 & R2 & R3 & R4 & R5
  R4 --> GUARD
  R1 & R2 & R3 & R5 & GUARD -->|read-only tx| NEO
  ROUTER --> EXPL --> NEO
  ROUTER --> AUDIT
  ER -->|batched UNWIND / MERGE| NEO
  GDS -. communities .-> R5
  R4 & EXPL -.-> LLM
  EVAL --> RET

  classDef neo fill:#e6f4ea,stroke:#018bff,color:#0b2a4a
  classDef sec fill:#fff4e5,stroke:#c2410c
  class DG,LG,IDX,GDS,APOC neo
  class AUTH,GUARD,AUDIT sec
```

### Query flow

```mermaid
sequenceDiagram
  autonumber
  actor U as Analyst
  participant A as FastAPI
  participant R as Router
  participant L as Entity linker
  participant G as Guardrails
  participant N as Neo4j
  participant X as Explainability
  U->>A: POST /v1/query (JWT)
  A->>A: verify token · role · tenant
  A->>R: question, tenant
  R->>L: link entities
  L->>N: exact n-gram index seek + full-text
  N-->>L: candidate entities
  R->>G: template / LLM Cypher
  G-->>R: approved (tenant-scoped, bounded, LIMIT)
  R->>N: execute (READ routing, timeout)
  N-->>R: entities + evidence paths
  Note over R: empty result → graph expansion → hybrid RAG
  R->>X: build answer
  X->>N: citations (MENTIONS → Chunk → Document) + subgraph
  X-->>A: answer · claims · citations · subgraph · Cypher
  A->>A: redact by role · write audit event
  A-->>U: explainable answer
```

### Graph model

```mermaid
flowchart LR
  subgraph HC["Healthcare (synthetic)"]
    ORG1[Organization] -->|CONDUCTS| ST[ResearchStudy]
    ST -->|INVESTIGATES| MED[Medication]
    ST -->|INVESTIGATES| CON[Condition]
    ST -->|REPORTS| F["Finding<br/>direction"]
    RD[ResearchDocument] -->|SUPPORTS| F
    GL[ClinicalGuideline] -->|REFERENCES| RD
    PO[Policy] -->|REFERENCES| RD
    MED -->|INVESTIGATED_FOR| CON
  end
  subgraph FIN["Financial services (synthetic)"]
    CU[Customer] -->|OWNS pct| OR[Organization]
    OR -->|OWNS pct| OR
    CU & OR -->|OWNS| AC[Account]
    AC -->|SENT| TX[Transaction] -->|RECEIVED_BY| AC
    TX -->|FLAGGED_BY| RI[RiskIndicator]
    AL[RiskAlert] -->|CONCERNS| AC
    EV[EvidenceDocument] -->|SUPPORTS| AL
    PL[Policy] -->|GOVERNS| PR[Product]
    RG[Regulation] -->|DEFINES| RQ[Requirement]
    PL -->|IMPLEMENTS| RQ
  end
  subgraph LEX["Lexical layer (both)"]
    CH[Chunk] -->|PART_OF| DOC[Document]
    CH -->|NEXT| CH
  end
  CH -.->|MENTIONS| ST & AC & AL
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
