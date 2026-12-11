from pathlib import Path

import pytest

from graphrag_platform.datagen import generate_finance, generate_healthcare
from graphrag_platform.embeddings import HashingEmbedder, cosine
from graphrag_platform.eval.metrics import mrr, ndcg_at_k, percentile, recall_at_k, set_prf
from graphrag_platform.ingestion.chunking import chunk_text
from graphrag_platform.ingestion.writer import document_rows, entity_rows, safe_label, safe_rel
from graphrag_platform.migrate import DEFAULT_PATH, pending, render, split_statements
from graphrag_platform.models import EntityBase, canonicalize
from graphrag_platform.ontology import DOMAINS, all_labels, schema_text
from graphrag_platform.resolution import candidates, cluster, make_noisy_records, pairwise_prf
from graphrag_platform.retrieval.base import RetrievedChunk, items_from_chunks, lucene_escape
from graphrag_platform.retrieval.linking import select_mentions
from graphrag_platform.retrieval.search import rrf
from graphrag_platform.retrieval.templates import bind_params, match_template


@pytest.fixture(scope="module")
def datasets():
    return [generate_healthcare(scale=0.5), generate_finance(scale=0.5)]


def test_generators_are_deterministic():
    a, b = generate_healthcare(scale=0.3), generate_healthcare(scale=0.3)
    assert a.stats() == b.stats()
    assert [q.gold for q in a.questions] == [q.gold for q in b.questions]


def test_generators_have_all_question_categories(datasets):
    for ds in datasets:
        cats = {q.category for q in ds.questions}
        assert {"single_hop", "multi_hop", "aggregation"} <= cats
        assert all(q.gold for q in ds.questions)
        ids = {e["id"] for e in ds.entities}
        assert all(g in ids for q in ds.questions for g in q.gold)
        labels = {e["id"]: e["label"] for e in ds.entities}
        assert all(labels[g] == q.target_label for q in ds.questions for g in q.gold)


def test_relationships_respect_ontology(datasets):
    for ds in datasets:
        labels = {e["id"]: e["label"] for e in ds.entities}
        allowed = {}
        for r in DOMAINS[ds.domain].relationships:
            allowed.setdefault(r.name, set()).update(
                (s, t) for s in r.source.split("|") for t in r.target.split("|"))
        for r in ds.relationships:
            assert (labels[r["start"]], labels[r["end"]]) in allowed[r["type"]], r


def test_every_question_matches_a_template_and_binds(datasets):
    """Simulates the linker with exact names: each question must route and bind correctly."""
    for ds in datasets:
        cands = [{"id": e["id"], "name": e["name"], "canonical_name": canonicalize(e["name"]),
                  "label": e["label"]} for e in ds.entities]
        for q in ds.questions:
            tpl = match_template(q.question, ds.domain)
            assert tpl and tpl.intent == q.intent, q.question
            linked = select_mentions(q.question, [c for c in cands if c["name"].lower() in q.question.lower()])
            assert bind_params(tpl, linked) == q.params, q.question


def test_select_mentions_prefers_longest_and_word_boundaries():
    c = [{"id": "1", "name": "Study Ab-1", "canonical_name": "study ab-1", "label": "S"},
         {"id": "2", "name": "Study Ab-12", "canonical_name": "study ab-12", "label": "S"}]
    assert [m["id"] for m in select_mentions("Which org conducts Study Ab-12?", c)] == ["2"]


def test_entity_model_and_rows(datasets):
    e = EntityBase(id="x", tenant_id="t", entity_type="Medication", ontology_class="hc:Medication",
                   name="Synthetic Medication A!", aliases=["Med A"], source_ids=["d#1"])
    row = e.to_neo4j()
    assert row["canonical_name"] == "synthetic medication a" and row["aliases_text"] == "Med A"
    with pytest.raises(ValueError):
        EntityBase(id="x", tenant_id="t", entity_type="M", ontology_class="m", name="n", source_ids=[])
    rows = entity_rows(datasets[0], "run", HashingEmbedder(32))
    assert set(rows) <= all_labels()
    restricted = rows["Provider"][0]
    assert restricted["sensitivity"] == "restricted" and len(restricted["embedding"]) == 32
    docs, chunks = document_rows(datasets[1], HashingEmbedder(32))
    assert len(chunks) >= len(docs) and all(c["mentions"] for c in chunks)


def test_label_allow_list():
    with pytest.raises(ValueError):
        safe_label("Evil`) DETACH DELETE n //")
    with pytest.raises(ValueError):
        safe_rel("OWNS]->() DELETE x //")
    assert safe_label("Medication") == "Medication"


def test_chunking():
    assert chunk_text("") == []
    words = " ".join(str(i) for i in range(450))
    ch = chunk_text(words, 200, 30)
    assert len(ch) == 3 and ch[1].split()[0] == "170" and ch[-1].split()[-1] == "449"


def test_embedder():
    e = HashingEmbedder(64)
    a, b, c = e.embed(["medication zorivex trial", "medication zorivex trial", "account transfer"])
    assert a == b and abs(cosine(a, a) - 1) < 1e-9 and cosine(a, c) < 0.9


def test_metrics():
    assert set_prf(["a", "b"], ["a", "c"]) == {"precision": 0.5, "recall": 0.5, "f1": 0.5, "exact": 0.0}
    assert set_prf([], ["a"])["f1"] == 0.0
    assert recall_at_k(["x", "a"], ["a"], 1) == 0 and recall_at_k(["x", "a"], ["a"], 2) == 1
    assert mrr(["x", "a"], ["a"]) == 0.5
    assert ndcg_at_k(["a", "b"], ["a", "b"], 10) == pytest.approx(1.0)
    assert percentile([1, 2, 3, 4], 50) == 2 and percentile([], 95) == 0


def test_rrf_and_items():
    x = RetrievedChunk("c1", "d1", "t", 0.9, [{"id": "e1", "label": "A", "name": "n"}])
    y = RetrievedChunk("c2", "d2", "t", 0.5, [{"id": "e2", "label": "B", "name": "m"}])
    fused = rrf([x, y], [y], k=2)
    assert fused[0].chunk_id == "c2"
    assert [i.id for i in items_from_chunks([x, y], "A")] == ["e1"]
    assert lucene_escape('a:b (c) "d"') == 'a\\:b \\(c\\) \\"d\\"'


def test_entity_resolution_quality():
    names = [f"{w} Holdings" for w in ["Alpha", "Bravo", "Charlie", "Delta", "Echo", "Foxtrot", "Golf",
                                        "Hotel", "India", "Juliet", "Kilo", "Lima"]]
    records, gold = make_noisy_records(names, seed=1, dup_rate=0.8)
    pairs = candidates(records, threshold=0.5)
    prf = pairwise_prf(cluster([r["id"] for r in records], pairs, 0.85), gold)
    assert prf["precision"] >= 0.9 and prf["recall"] >= 0.8


def test_migrations_render_and_order():
    files = sorted(DEFAULT_PATH.glob("V*.cypher"))
    assert [f.name[:4] for f in files] == ["V001", "V002", "V003"]
    assert [f.name[:4] for f in pending(files, {"V001"}, "community")] == ["V003"]
    assert len(pending(files, set(), "enterprise")) == 3
    stmts = split_statements(render(files[2].read_text(), 128))
    assert all("{{" not in s for s in stmts) and any("128" in s for s in stmts)
    assert all(s.upper().startswith(("CREATE", "DROP")) for f in files for s in split_statements(f.read_text()))


def test_schema_text_and_owl_in_sync():
    assert "tenant_id = $tenant" in schema_text("finance")
    for d in DOMAINS.values():
        ttl = (Path(__file__).resolve().parents[2] / "ontology" / f"{d.name}.ttl").read_text()
        for cls in d.classes:
            assert f"{d.prefix}:{cls} a owl:Class" in ttl
        for r in d.relationships:
            assert f"{d.prefix}:{r.name} a owl:ObjectProperty" in ttl


def test_ngrams_cover_multiword_names():
    from graphrag_platform.retrieval.linking import ngrams

    g = ngrams("Which research studies connect Medication Zorivex to Condition Ravi-lex?")
    assert "medication zorivex" in g and "condition ravi-lex" in g


@pytest.mark.parametrize("hashseed", ["1", "2"])
def test_generators_deterministic_across_processes(hashseed):
    """seed and benchmark run in separate processes; set ordering must not leak into data."""
    import os
    import subprocess
    import sys

    code = ("import hashlib,json;from graphrag_platform.datagen import *;"
            "d=[generate_healthcare(scale=0.3),generate_finance(scale=0.3)];"
            "print(hashlib.sha256(json.dumps([[x.entities,x.relationships,x.documents,"
            "[q.gold for q in x.questions]] for x in d],sort_keys=True).encode()).hexdigest())")
    outs = {subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                           env={**os.environ, "PYTHONHASHSEED": h}).stdout for h in (hashseed, "99")}
    assert len(outs) == 1, outs
