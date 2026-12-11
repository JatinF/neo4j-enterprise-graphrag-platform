# Hands-on GraphRAG workshop (half day)

Audience: customer data engineers and architects. Prerequisites: Docker, Python 3.11+, this repo.

## Lab 1: Model and load (45 min)
1. Read `ontology.py`; add a property or relationship; run `python scripts/export_owl.py`.
2. `graphrag migrate` and inspect `SHOW CONSTRAINTS` / `SHOW INDEXES`.
3. `graphrag seed --scale 0.3`; in Neo4j Browser explore `MATCH p=(:Customer)-[:OWNS*1..3]->(:Organization) RETURN p LIMIT 25`.

## Lab 2: Retrieval side by side (45 min)
1. `graphrag ask finance "Which customers are connected to <org> through multiple levels of ownership?"`
2. Call `/v1/query` with `strategy` = `vector`, `hybrid`, `graph_expand`, `text2cypher`; compare results.
3. Exercise: explain why vector RAG misses customers four levels up.

## Lab 3: Write a template (40 min)
1. Add an intent to `retrieval/templates.py` (e.g. "Which products does customer X hold?").
2. Add a paraphrase in `datagen/paraphrase.py`; run `pytest tests/unit -q` (guardrail and routing tests).
3. `PROFILE` the template in Browser: confirm an index seek at the anchor.

## Lab 4: Guardrails and security (30 min)
1. Try to break `/v1/cypher/validate` (write clauses, procedures, missing `$tenant`, unbounded paths).
2. Compare `viewer` vs `investigator` responses for a customer entity.

## Lab 5: Measure (30 min)
1. `graphrag benchmark --scale 0.3` and `graphrag benchmark --unseen --scale 0.3`.
2. Discuss: what does the gap between seen and unseen phrasing mean for production?

Wrap-up: map the customer's own top 10 questions to intents; identify which need new templates.
