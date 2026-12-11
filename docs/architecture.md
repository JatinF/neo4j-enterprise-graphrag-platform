# Architecture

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

## Query flow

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

## Graph model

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

## One canonical graph, two layers

* **Domain graph**: every node carries `:Entity` plus its ontology class (`:Entity:Medication`), with
  the identity/provenance contract in `models.EntityBase` (`tenant_id`, `id`, `canonical_name`,
  `source_ids`, `extraction_method`, `confidence`, `sensitivity`, `pipeline_run_id`, `version`, ...).
* **Lexical graph**: `(:Chunk)-[:PART_OF]->(:Document)`, `(:Chunk)-[:NEXT]->(:Chunk)`,
  `(:Chunk)-[:MENTIONS]->(:Entity)`. This is what links every graph answer back to source text.
* **Communities**: `(:Entity)-[:IN_COMMUNITY]->(:Community {summary, summary_embedding})` from GDS Leiden.

## Where each requirement lives

| Capability | Module |
|---|---|
| Driver, managed transactions, EXPLAIN/PROFILE | `src/graphrag_platform/db.py` |
| Versioned schema migrations | `cypher/migrations`, `migrate.py` |
| Ontology (OWL + SHACL generated) | `ontology.py`, `scripts/export_owl.py`, `ontology/` |
| Synthetic data with ground truth | `datagen/` |
| Batched, idempotent ingestion | `ingestion/writer.py` |
| LLM KG construction (neo4j-graphrag SimpleKGPipeline) | `ingestion/unstructured.py` |
| Entity resolution | `resolution.py` |
| Retrievers R1-R4, R6 | `retrieval/` |
| GDS (PageRank, Leiden) + R5 global search | `gds.py` |
| Text2Cypher guardrails | `guardrails.py` |
| LangChain / LlamaIndex adapters, LangGraph agent | `adapters.py` |
| Citations + evidence subgraph | `explain.py` |
| Benchmark + metrics | `eval/` |
| AuthN/Z, redaction, audit | `security.py`, `cypher/security/rbac_enterprise.cypher` |
| PROFILE case studies | `perf.py` |
| API / UI | `api/main.py`, `ui/` |
| Deploy | `docker-compose.yml`, `Dockerfile`, `deploy/helm` |
