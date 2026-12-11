"""LLM knowledge-graph construction from unstructured text using the official
neo4j-graphrag SimpleKGPipeline, constrained by the ontology schema.

Optional path (pip install -e .[graphrag,llm]); the benchmark uses structured
synthetic data so its results do not depend on a paid LLM.
"""

from __future__ import annotations

import asyncio
from typing import Any

from ..ontology import DOMAINS


def kg_schema(domain: str) -> dict[str, Any]:
    d = DOMAINS[domain]
    triples = []
    for r in d.relationships:
        for s in r.source.split("|"):
            for t in r.target.split("|"):
                triples.append((s, r.name, t))
    return {"node_types": list(d.classes), "relationship_types": sorted({r.name for r in d.relationships}),
            "patterns": triples}


def build_pipeline(driver, domain: str, llm_model: str = "claude-sonnet-5-5"):
    from neo4j_graphrag.embeddings import SentenceTransformerEmbeddings
    from neo4j_graphrag.experimental.pipeline.kg_builder import SimpleKGPipeline
    from neo4j_graphrag.llm import AnthropicLLM

    s = kg_schema(domain)
    return SimpleKGPipeline(
        llm=AnthropicLLM(model_name=llm_model, model_params={"max_tokens": 2000}),
        driver=driver,
        embedder=SentenceTransformerEmbeddings(),
        entities=s["node_types"],
        relations=s["relationship_types"],
        potential_schema=s["patterns"],
        from_pdf=False,
        perform_entity_resolution=True,
    )


def extract_text(driver, domain: str, text: str) -> Any:
    return asyncio.run(build_pipeline(driver, domain).run_async(text=text))
