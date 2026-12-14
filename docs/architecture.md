# Architecture

```mermaid
flowchart TB
  subgraph Clients["Clients & Integrations"]
    direction LR
    UI["React + Cytoscape.js UI<br/>Chat · Evidence Graph · Cypher Inspector"]
    CLI["graphrag CLI<br/>migrate · seed · enrich · benchmark"]
    EXT["LangChain / LlamaIndex<br/>Framework Adapters"]
  end

  subgraph API["FastAPI Control & Query Plane"]
    direction TB
    AUTH["AuthN / AuthZ<br/>JWT · OIDC · 5-Role RBAC"]
    ROUTER{{"R6 Router / LangGraph Agent<br/>plan -> retrieve -> ground-check -> answer"}}

    subgraph RET["Unified Retrieval Engine"]
      direction LR
      R1["R1 Vector<br/>Cosine Similarity"]
      R2["R2 Hybrid<br/>Vector + Full-Text RRF"]
      R3["R3 Local Graph<br/>Entity-Linked Expansion"]
      R4["R4 Text2Cypher<br/>Templates + LLM"]
      R5["R5 Global<br/>Leiden Communities"]
    end

    GUARD["Cypher Guardrails<br/>Read-Only · Tenant Scope · Bounded Hops<br/>LIMIT Injection · EXPLAIN Plan Check"]
    EXPL["Explainability Engine<br/>Claim Citations · Evidence Subgraph"]
    AUDIT[("Append-Only Audit Log<br/>Role-Based Redaction")]
  end

  subgraph ING["Ingestion & Ontology Pipeline"]
    direction TB
    SRC["Data Sources<br/>PDF · CSV · JSON · SQL · CDC (Debezium/Kafka)<br/>Synthetic Generators + Ground Truth"]
    CHUNK["Chunking & Embeddings<br/>Deterministic / MiniLM-L6-v2"]
    EXTR["KG Extraction<br/>Structured Mapping · SimpleKGPipeline"]
    ER["Entity Resolution<br/>RapidFuzz · Embeddings · GDS WCC · APOC Merge"]
    ONT["Ontology Registry<br/>ontology.py -> OWL · SHACL · Allow-List"]
    SRC --> CHUNK
    CHUNK --> EXTR
    EXTR --> ER
    ONT -. "schema & allow-list" .-> EXTR
  end

  subgraph NEO["Neo4j 5 Enterprise / Community / AuraDB"]
    direction TB
    DG[("Domain Graph<br/>:Entity:Medication · :Entity:Account")]
    LG[("Lexical Graph<br/>Document · Chunk · MENTIONS")]
    IDX["Native Indexes<br/>Composite Range · Full-Text · Vector"]
    GDS["Graph Data Science<br/>PageRank · Leiden · WCC"]
    APOC["APOC Core<br/>mergeNodes · Path Expansion"]
  end

  subgraph OPS["Evaluation, LLM & Observability"]
    direction LR
    LLM["LLM Providers<br/>Anthropic · OpenAI · Ollama"]
    EVAL["Benchmark & Eval Suite<br/>RAG vs GraphRAG · RAGAS · LLM-as-Judge"]
    OBS["Observability & Deploy<br/>Prometheus · Helm/EKS · 3-Primary HA"]
  end

  UI --> AUTH
  EXT --> AUTH
  AUTH --> ROUTER
  CLI --> ING

  ROUTER --> R1
  ROUTER --> R2
  ROUTER --> R3
  ROUTER --> R4
  ROUTER --> R5
  R4 --> GUARD

  R1 -->|"read-only tx"| NEO
  R2 -->|"read-only tx"| NEO
  R3 -->|"read-only tx"| NEO
  R5 -->|"read-only tx"| NEO
  GUARD -->|"validated read-only tx"| NEO

  ROUTER --> EXPL
  EXPL --> NEO
  ROUTER --> AUDIT
  ER -->|"batched UNWIND / MERGE"| NEO

  GDS -. "community summaries" .-> R5
  R4 -. "Cypher gen" .-> LLM
  EXPL -. "synthesis" .-> LLM
  EVAL --> RET
  API -. "metrics" .-> OBS

  classDef client fill:#eef2ff,stroke:#4f46e5,color:#1e1b4b
  classDef core fill:#f0f9ff,stroke:#0284c7,color:#0c4a6e
  classDef sec fill:#fff7ed,stroke:#c2410c,color:#7c2d12
  classDef neo fill:#ecfdf5,stroke:#059669,color:#064e3b
  classDef ing fill:#faf5ff,stroke:#7c3aed,color:#3b0764
  classDef ops fill:#f8fafc,stroke:#475569,color:#0f172a

  class UI,CLI,EXT client
  class ROUTER,R1,R2,R3,R4,R5,EXPL core
  class AUTH,GUARD,AUDIT sec
  class DG,LG,IDX,GDS,APOC neo
  class SRC,CHUNK,EXTR,ER,ONT ing
  class LLM,EVAL,OBS ops
```

## Query flow

```mermaid
sequenceDiagram
  autonumber
  actor U as Analyst
  participant A as FastAPI + Auth
  participant R as R6 Router
  participant L as Entity Linker
  participant G as Cypher Guardrails
  participant N as Neo4j 5
  participant X as Explainability

  U->>A: POST /v1/query (JWT)
  A->>A: Verify JWT · resolve role & tenant
  A->>R: Dispatch question + tenant context

  R->>L: Extract & link candidate entities
  L->>N: Exact n-gram index seek + full-text search
  N-->>L: Ranked candidate entities
  L-->>R: Linked entity IDs

  R->>G: Submit template or LLM-generated Cypher
  G->>N: EXPLAIN plan check (read-only, bounded, LIMIT)
  N-->>G: Execution plan verified
  G-->>R: Approved tenant-scoped query

  R->>N: Execute query (READ routing, timeout)
  N-->>R: Matched entities & evidence paths

  Note over R,N: Fallback chain on empty result: Text2Cypher -> Graph Expansion -> Hybrid RAG

  R->>X: Synthesize grounded answer
  X->>N: Fetch provenance (MENTIONS -> Chunk -> Document) & subgraph
  N-->>X: Source chunks + evidence subgraph
  X-->>A: Answer · claims · citations · subgraph · Cypher

  A->>A: Apply role-based redaction & append audit event
  A-->>U: Explainable JSON response
```

## Graph model

```mermaid
flowchart LR
  subgraph HC["Healthcare Knowledge Graph (Synthetic)"]
    direction TB
    ORG1["Organization"] -->|"CONDUCTS"| ST["ResearchStudy"]
    ST -->|"INVESTIGATES"| MED["Medication"]
    ST -->|"INVESTIGATES"| CON["Condition"]
    ST -->|"REPORTS"| F["Finding (direction)"]
    RD["ResearchDocument"] -->|"SUPPORTS"| F
    GL["ClinicalGuideline"] -->|"REFERENCES"| RD
    PO["Policy"] -->|"REFERENCES"| RD
    MED -->|"INVESTIGATED_FOR"| CON
  end

  subgraph FIN["Financial Services Risk Graph (Synthetic)"]
    direction TB
    CU["Customer"] -->|"OWNS (pct)"| OR["Organization"]
    OR -->|"OWNS (pct)"| OR
    CU -->|"OWNS"| AC["Account"]
    OR -->|"OWNS"| AC
    AC -->|"SENT"| TX["Transaction"]
    TX -->|"RECEIVED_BY"| AC
    TX -->|"FLAGGED_BY"| RI["RiskIndicator"]
    AL["RiskAlert"] -->|"CONCERNS"| AC
    EV["EvidenceDocument"] -->|"SUPPORTS"| AL
    PL["Policy"] -->|"GOVERNS"| PR["Product"]
    RG["Regulation"] -->|"DEFINES"| RQ["Requirement"]
    PL -->|"IMPLEMENTS"| RQ
  end

  subgraph LEX["Lexical & Community Layer (Shared)"]
    direction TB
    CH["Chunk"] -->|"PART_OF"| DOC["Document"]
    CH -->|"NEXT"| CH
    COM["Community (Leiden)"]
  end

  CH -.->|"MENTIONS"| ST
  CH -.->|"MENTIONS"| AC
  CH -.->|"MENTIONS"| AL
  ST -.->|"IN_COMMUNITY"| COM
  AC -.->|"IN_COMMUNITY"| COM

  classDef hc fill:#eff6ff,stroke:#2563eb,color:#1e3a8a
  classDef fin fill:#fefce8,stroke:#ca8a04,color:#713f12
  classDef lex fill:#ecfdf5,stroke:#059669,color:#064e3b

  class ORG1,ST,MED,CON,F,RD,GL,PO hc
  class CU,OR,AC,TX,RI,AL,EV,PL,PR,RG,RQ fin
  class CH,DOC,COM lex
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
