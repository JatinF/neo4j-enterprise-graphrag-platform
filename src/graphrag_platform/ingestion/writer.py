"""Idempotent, batched graph writer (plain Cypher + UNWIND; APOC not required).

Labels and relationship types cannot be Cypher parameters, so they are validated
against the ontology allow-list before being interpolated.
"""

from __future__ import annotations

import time
import uuid
from collections import defaultdict
from datetime import UTC, datetime

from ..datagen.base import Dataset
from ..db import Graph
from ..embeddings import Embedder
from ..models import EntityBase, canonicalize
from ..ontology import DOMAINS, all_labels, all_rel_types
from .chunking import chunk_text, content_hash


def safe_label(label: str) -> str:
    if label not in all_labels():
        raise ValueError(f"label {label!r} is not in the ontology")
    return label


def safe_rel(rel: str) -> str:
    if rel not in all_rel_types():
        raise ValueError(f"relationship {rel!r} is not in the ontology")
    return rel


def entity_rows(ds: Dataset, run_id: str, embedder: Embedder) -> dict[str, list[dict]]:
    by_label: dict[str, list[dict]] = defaultdict(list)
    prefix = DOMAINS[ds.domain].prefix
    names = [e["name"] for e in ds.entities]
    vecs = embedder.embed(names)
    sensitive = DOMAINS[ds.domain].restricted_properties
    for e, vec in zip(ds.entities, vecs, strict=True):
        model = EntityBase(
            id=e["id"], tenant_id=ds.tenant_id, entity_type=e["label"],
            ontology_class=f"{prefix}:{e['label']}", name=e["name"],
            source_ids=[f"datagen:{ds.domain}"], extraction_method="structured",
            sensitivity="restricted" if e["label"] in sensitive else "internal",
            pipeline_run_id=run_id, properties=e["props"],
        )
        row = model.to_neo4j()
        row["embedding"] = vec
        by_label[safe_label(e["label"])].append(row)
    return by_label


def write_dataset(graph: Graph, ds: Dataset, embedder: Embedder, batch_size: int = 2000) -> dict:
    run_id = f"run-{datetime.now(UTC):%Y%m%dT%H%M%S}-{uuid.uuid4().hex[:6]}"
    t0 = time.perf_counter()
    counts: dict[str, int] = {}

    for label, rows in entity_rows(ds, run_id, embedder).items():
        cypher = (
            "UNWIND $rows AS r "
            "MERGE (e:Entity {tenant_id: r.tenant_id, id: r.id}) "
            f"SET e += r, e:`{label}`"
        )
        counts[label] = graph.write_batches(cypher, rows, batch_size)

    rels: dict[str, list[dict]] = defaultdict(list)
    for r in ds.relationships:
        rels[safe_rel(r["type"])].append(
            {"start": r["start"], "end": r["end"],
             "props": {**r["props"], "tenant_id": ds.tenant_id, "pipeline_run_id": run_id,
                       "extraction_method": "structured", "confidence": 1.0}}
        )
    for rtype, rows in rels.items():
        cypher = (
            "UNWIND $rows AS r "
            "MATCH (a:Entity {tenant_id: $tenant, id: r.start}) "
            "MATCH (b:Entity {tenant_id: $tenant, id: r.end}) "
            f"MERGE (a)-[x:`{rtype}`]->(b) SET x += r.props"
        )
        counts[f"rel:{rtype}"] = graph.write_batches(cypher, rows, batch_size, tenant=ds.tenant_id)

    counts.update(write_documents(graph, ds, embedder, run_id, batch_size))
    graph.write(
        "MERGE (r:PipelineRun {id: $id}) SET r.tenant_id=$tenant, r.domain=$domain, "
        "r.finished_at=datetime(), r.seconds=$secs, r.counts=$counts_json",
        id=run_id, tenant=ds.tenant_id, domain=ds.domain,
        secs=round(time.perf_counter() - t0, 2), counts_json=str(counts),
    )
    return {"run_id": run_id, "counts": counts}


def document_rows(ds: Dataset, embedder: Embedder) -> tuple[list[dict], list[dict]]:
    docs, chunks = [], []
    for d in ds.documents:
        docs.append({"id": d["id"], "tenant_id": ds.tenant_id, "title": d["title"], "doc_type": d["doc_type"],
                     "uri": f"synthetic://{ds.domain}/{d['id']}", "content_hash": content_hash(d["text"])})
        for i, text in enumerate(chunk_text(d["text"])):
            chunks.append({"id": f"{d['id']}#c{i}", "document_id": d["id"], "tenant_id": ds.tenant_id,
                           "index": i, "text": text, "mentions": d["mentions"]})
    vecs = embedder.embed([c["text"] for c in chunks])
    for c, v in zip(chunks, vecs, strict=True):
        c["embedding"] = v
    return docs, chunks


def write_documents(graph: Graph, ds: Dataset, embedder: Embedder, run_id: str, batch_size: int) -> dict:
    docs, chunks = document_rows(ds, embedder)
    n_docs = graph.write_batches(
        "UNWIND $rows AS r MERGE (d:Document {tenant_id: r.tenant_id, id: r.id}) "
        "SET d += r, d.pipeline_run_id = $run", docs, batch_size, run=run_id)
    n_chunks = graph.write_batches(
        "UNWIND $rows AS r "
        "MATCH (d:Document {tenant_id: r.tenant_id, id: r.document_id}) "
        "MERGE (c:Chunk {tenant_id: r.tenant_id, id: r.id}) "
        "SET c.text = r.text, c.index = r.index, c.document_id = r.document_id, c.embedding = r.embedding "
        "MERGE (c)-[:PART_OF]->(d) "
        "WITH c, r UNWIND r.mentions AS mid "
        "MATCH (e:Entity {tenant_id: r.tenant_id, id: mid}) "
        "MERGE (c)-[:MENTIONS]->(e)",
        chunks, batch_size // 4 or 1)
    graph.write(
        "MATCH (c:Chunk {tenant_id: $tenant}) WITH c ORDER BY c.document_id, c.index "
        "WITH c.document_id AS doc, collect(c) AS cs "
        "UNWIND range(0, size(cs) - 2) AS i "
        "WITH cs[i] AS a, cs[i + 1] AS b MERGE (a)-[:NEXT]->(b)",
        tenant=ds.tenant_id)
    return {"Document": n_docs, "Chunk": n_chunks}


def canonical(name: str) -> str:
    return canonicalize(name)
