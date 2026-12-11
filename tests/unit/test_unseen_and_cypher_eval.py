from graphrag_platform.datagen import generate_finance, generate_healthcare
from graphrag_platform.datagen.paraphrase import PARAPHRASES, paraphrase_dataset
from graphrag_platform.eval.cypher_eval import render_cypher_markdown, summarize_cypher_eval
from graphrag_platform.retrieval.templates import TEMPLATES, match_template


def test_every_intent_has_paraphrases():
    assert {t.intent for t in TEMPLATES} == set(PARAPHRASES)


def test_paraphrases_never_match_templates_and_keep_gold():
    for ds in (generate_healthcare(scale=0.4), generate_finance(scale=0.4)):
        u = paraphrase_dataset(ds)
        assert len(u.questions) == len(ds.questions)
        for a, b in zip(ds.questions, u.questions, strict=True):
            assert match_template(b.question, ds.domain) is None, b.question
            assert a.gold == b.gold and a.params == b.params and b.question != a.question
            for pid in b.params.values():
                assert ds.name_of(pid) in b.question


def test_text2cypher_prompt_leaves_intent_out():
    from graphrag_platform.retrieval.graph import Text2CypherRetriever

    r = Text2CypherRetriever(graph=None, domain="finance", use_templates=False, exclude_intents=("alert_evidence",))
    p = r.build_prompt("q", [])
    assert "What evidence supports Risk Alert X?" not in p and "Which policies govern the X product?" in p


def test_cypher_eval_summary():
    rows = [{"phrasing": "unseen", "category": "multi_hop", "executed": True, "attempts": 1,
             "guardrail_codes": [], "f1": 1.0, "exact": 1.0, "latency_ms": 5},
            {"phrasing": "unseen", "category": "multi_hop", "executed": False, "attempts": 3,
             "guardrail_codes": ["WRITE_CLAUSE"], "f1": 0.0, "exact": 0.0, "latency_ms": 7}]
    s = summarize_cypher_eval(rows)
    o = s["overall"]["unseen"]
    assert o["executed_rate"] == 0.5 and o["first_try_rate"] == 0.5 and o["guardrail_block_rate"] == 0.5
    assert s["guardrail_codes"] == {"WRITE_CLAUSE": 1}
    assert "leave-one-intent-out" in render_cypher_markdown(s, {"model": "m"})
