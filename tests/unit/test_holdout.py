from graphrag_platform.datagen import generate_finance, generate_healthcare
from graphrag_platform.datagen.holdout import NEW_INTENTS, REWORDED, holdout_dataset
from graphrag_platform.datagen.holdout2 import base_datasets, holdout2_dataset
from graphrag_platform.eval.cypher_eval import bootstrap_ci
from graphrag_platform.explain import snippet_around
from graphrag_platform.retrieval.base import Item
from graphrag_platform.retrieval.graph import Text2CypherRetriever, contract_problem, keep_disagreeing
from graphrag_platform.retrieval.templates import TEMPLATES, match_template


def test_holdout_has_no_template_match_and_new_question_types():
    known = {t.intent for t in TEMPLATES}
    assert set(REWORDED) == known
    for ds in (generate_healthcare(), generate_finance()):
        h = holdout_dataset(ds)
        assert all(match_template(q.question, ds.domain) is None for q in h.questions)
        assert all(q.gold and "{" not in q.question for q in h.questions)
        new = {q.intent for q in h.questions} - known
        assert new == {i[0] for i in NEW_INTENTS[ds.domain]}
        assert [q.question for q in h.questions] == [q.question for q in holdout_dataset(ds).questions]


class FakeGraph:
    def __init__(self):
        self.queries = 0

    def read(self, cypher, **params):
        if "entity_names" in cypher or "canonical_name IN" in cypher:
            return []
        if "WHERE e.id IN $ids" in cypher:
            return [{"id": "fin-pol-01", "name": "Policy Zed", "label": "Policy"}]
        self.queries += 1
        if self.queries == 1:
            return [{"name": "Policy Zed"}]
        return [{"id": "fin-pol-01", "label": "wrong"}, {"id": "fin-pol-01"}, {"id": "not-an-entity"}]

    def explain(self, cypher, **params):
        return {}


class FakeLLM:
    def __init__(self):
        self.prompts = []

    def complete(self, system, prompt, max_tokens=800):
        self.prompts.append(prompt)
        return "MATCH (p:Policy {tenant_id: $tenant}) RETURN p.name AS name"


def test_wrong_result_shape_is_repaired_and_ids_resolved_from_graph():
    llm = FakeLLM()
    res = Text2CypherRetriever(FakeGraph(), "finance", llm, use_templates=False).retrieve("q", "finance-demo")
    assert res.attempts == 2 and "Previous query" in llm.prompts[1]
    assert [(i.id, i.label, i.name) for i in res.items] == [("fin-pol-01", "Policy", "Policy Zed")]


def test_contract_bootstrap_and_snippet():
    assert contract_problem([]) and contract_problem([{"name": "x"}]) and contract_problem([{"id": "x"}]) is None
    assert bootstrap_ci([1.0] * 10) == [1.0, 1.0]
    low, high = bootstrap_ci([0.0, 1.0] * 20)
    assert low < 0.5 < high
    assert "Zorvex" in snippet_around("x" * 500 + " Zorvex " + "y" * 500, "Zorvex")


def test_second_holdout_uses_unseen_entities_and_no_template_matches():
    for base, demo in zip(base_datasets(), (generate_healthcare(), generate_finance()), strict=True):
        h = holdout2_dataset(base)
        assert h.tenant_id != demo.tenant_id and h.questions
        assert all(q.gold and match_template(q.question, h.domain) is None for q in h.questions)
        assert not {q.intent for q in h.questions} & {t.intent for t in TEMPLATES}


def test_disagreement_filter_keeps_only_studies_that_take_a_side():
    items = [Item(i, "ResearchStudy", i) for i in "abc"]
    kept = keep_disagreeing(items, {"a": ["positive"], "b": ["negative"], "c": ["null"]})
    assert [(i.id, i.evidence) for i in kept] == [("a", ["positive"]), ("b", ["negative"])]
    assert keep_disagreeing(items, {"a": ["positive"], "b": ["null"]}) == items
