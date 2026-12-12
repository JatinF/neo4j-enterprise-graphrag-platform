from graphrag_platform.datagen import generate_finance, generate_healthcare
from graphrag_platform.eval.llm_eval import (
    cohen_kappa,
    parse_rubric,
    parse_scores,
    render_llm_markdown,
    sample_questions,
    summarize_llm_eval,
)
from graphrag_platform.eval.scoring import mentioned, score_answer


def test_parse_scores_robust():
    s = parse_scores('Sure! {"faithfulness": 0.9, "answer_relevancy": "1", "correctness": 3, "reason": "ok"}')
    assert s["faithfulness"] == 0.9 and s["answer_relevancy"] == 1.0 and s["correctness"] == 1.0 and s["parsed"]
    bad = parse_scores("no json here")
    assert bad["parsed"] is False and bad["correctness"] == 0.0


def test_kappa_and_name_hits():
    assert cohen_kappa([True, False, True, False], [True, False, True, False]) == 1.0
    assert cohen_kappa([True, True], [True, True]) == 1.0
    assert abs(cohen_kappa([True, False, True, False], [False, True, False, True]) + 1.0) < 1e-9
    assert mentioned("The answer is Zorvex-12 and Study Ab-1.", ["Study Zorvex-12", "Study Ab-12"]) == ["Study Zorvex-12"]


def test_sampling_is_stratified_and_deterministic():
    ds = [generate_healthcare(scale=0.4), generate_finance(scale=0.4)]
    a, b = sample_questions(ds, 2), sample_questions(ds, 2)
    assert [q.id for _, q in a] == [q.id for _, q in b]
    cats = {(d.domain, q.category) for d, q in a}
    assert len(cats) >= 6 and all(len(q.gold) <= 15 for _, q in a)


def test_summary_and_markdown():
    rows = []
    for strat, corr, f1 in (("vector_rag", 0.2, 0.0), ("graphrag_router", 0.9, 1.0)):
        rows.append({"strategy": strat, "category": "multi_hop", "faithfulness": 1.0, "answer_relevancy": 1.0,
                     "correctness": corr, "context_recall": f1, "answer_recall": f1, "answer_precision": f1,
                     "answer_f1": f1, "grounding": 1.0, "rubric_correctness": corr, "parsed": True})
    s = summarize_llm_eval(rows)
    assert s["judge_calibration"]["agreement"] == 1.0 and s["judge_calibration"]["cohen_kappa"] == 1.0
    md = render_llm_markdown(s, {"generator": "g", "judge": "j"})
    assert "GraphRAG router" in md and "Cohen" in md


def test_score_answer_counts_wrong_names_and_grounding():
    universe = ["Policy Alphaone", "Policy Betatwo", "Policy Gammathree"]
    s = score_answer("Alphaone and Policy Gammathree", ["Policy Alphaone", "Policy Betatwo"], universe,
                     "Which policies?", context="Policy Alphaone")
    assert s["answer_recall"] == 0.5 and s["answer_precision"] == 0.5 and s["grounding"] == 0.5


def test_parse_rubric():
    assert parse_rubric('{"found": ["A"], "extra": []}', ["a", "b"]) == 2 / 3
    assert parse_rubric('{"found": ["A", "b"], "extra": ["c"]}', ["a", "b"]) == 0.8
    assert parse_rubric("nonsense", ["a"]) == 0.0
