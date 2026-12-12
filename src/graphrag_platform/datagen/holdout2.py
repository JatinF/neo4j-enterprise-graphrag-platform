"""Second frozen holdout: unseen entities, new relationship paths and new wording.

The graphs are generated with seeds used nowhere else and loaded into their own tenants, so no
entity, edge or question here has appeared in development. Committed before the multi-entity
(comparison) retrieval changes it is used to measure; do not tune against it. It was written by
the platform's author, who had seen category-level scores of the first holdout, so it is frozen
and unseen but not third-party.
"""

from __future__ import annotations

import itertools
import random
from collections.abc import Callable

from .base import Dataset, Question
from .finance import generate_finance
from .healthcare import generate_healthcare
from .holdout import MAX_GOLD, _Walk

SEEDS = {"healthcare": 101, "finance": 103}
TENANTS = {"healthcare": "healthcare-holdout2", "finance": "finance-holdout2"}


def _findings(w: _Walk, study: str) -> set[str]:
    return {w.props[f]["direction"] for f in w.fwd([study], "REPORTS")}


def _pair_directions(w: _Walk, med: str, cond: str) -> set[str]:
    studies = w.back([med], "INVESTIGATES") & w.back([cond], "INVESTIGATES")
    return set().union(*(_findings(w, s) for s in studies)) if studies else set()


# (intent, category, ((parameter, label), ...), target label, wording, gold function)
INTENTS: dict[str, list[tuple[str, str, tuple, str, str, Callable]]] = {
    "healthcare": [
        ("symptom_conditions", "single_hop", (("symptom", "Symptom"),), "Condition",
         "{symptom} shows up in which conditions?",
         lambda w, s: w.back([s], "HAS_SYMPTOM")),
        ("condition_organizations", "multi_hop", (("condition", "Condition"),), "Organization",
         "Who has been researching {condition}? Name the institutes.",
         lambda w, c: w.back(w.back([c], "INVESTIGATES"), "CONDUCTS")),
        ("symptom_medications", "multi_hop", (("symptom", "Symptom"),), "Medication",
         "Which drugs have been looked at for any condition that presents with {symptom}?",
         lambda w, s: w.back(w.back([s], "HAS_SYMPTOM"), "INVESTIGATED_FOR")),
        ("provider_studies", "multi_hop", (("provider", "Provider"),), "ResearchStudy",
         "What studies came out of the institute where {provider} works?",
         lambda w, p: w.fwd(w.fwd([p], "AFFILIATED_WITH"), "CONDUCTS")),
        ("organization_conditions", "aggregation", (("organization", "Organization"),), "Condition",
         "Summarise every condition that {organization} has researched.",
         lambda w, o: w.fwd(w.fwd([o], "CONDUCTS"), "INVESTIGATES", "Condition")),
        ("negative_studies", "comparison", (("condition", "Condition"),), "ResearchStudy",
         "Among research on {condition}, which work came back negative?",
         lambda w, c: {s for s in w.back([c], "INVESTIGATES") if "negative" in _findings(w, s)}),
        ("shared_conditions", "comparison", (("first", "Medication"), ("second", "Medication")), "Condition",
         "What conditions have both {first} and {second} been investigated for?",
         lambda w, a, b: w.fwd([a], "INVESTIGATED_FOR") & w.fwd([b], "INVESTIGATED_FOR")),
        ("disagreeing_studies", "comparison", (("medication", "Medication"), ("condition", "Condition")),
         "ResearchStudy",
         "Is the evidence on {medication} for {condition} contradictory? List the studies that clash.",
         lambda w, m, c: {s for s in w.back([m], "INVESTIGATES") & w.back([c], "INVESTIGATES")
                          if _findings(w, s) & {"positive", "negative"}}
         if {"positive", "negative"} <= _pair_directions(w, m, c) else set()),
    ],
    "finance": [
        ("account_owner", "single_hop", (("account", "Account"),), "Customer",
         "Who is the customer holding {account}?",
         lambda w, a: w.back([a], "OWNS", "Customer")),
        ("requirement_regulation", "single_hop", (("requirement", "Requirement"),), "Regulation",
         "{requirement} originates from which regulation?",
         lambda w, r: w.back([r], "DEFINES")),
        ("counterparty_organizations", "aggregation", (("counterparty", "Counterparty"),), "Organization",
         "List the companies that do business with {counterparty}.",
         lambda w, c: w.back([c], "TRANSACTS_WITH")),
        ("alert_product", "multi_hop", (("alert", "RiskAlert"),), "Product",
         "What kind of product is behind {alert}?",
         lambda w, a: w.fwd(w.fwd([a], "CONCERNS", "Account"), "OF_PRODUCT")),
        ("regulation_products", "multi_hop", (("regulation", "Regulation"),), "Product",
         "Which offerings are touched by {regulation} through the policies that implement it?",
         lambda w, r: w.fwd(w.back(w.fwd([r], "DEFINES"), "IMPLEMENTS"), "GOVERNS")),
        ("common_counterparties", "comparison", (("first", "Organization"), ("second", "Organization")),
         "Counterparty", "Which counterparties do {first} and {second} have in common?",
         lambda w, a, b: w.fwd([a], "TRANSACTS_WITH") & w.fwd([b], "TRANSACTS_WITH")),
        ("common_policies", "comparison", (("first", "Product"), ("second", "Product")), "Policy",
         "Is any single policy responsible for both the {first} and the {second}? Which?",
         lambda w, a, b: w.back([a], "GOVERNS") & w.back([b], "GOVERNS")),
    ],
}


def base_datasets() -> list[Dataset]:
    return [generate_healthcare(seed=SEEDS["healthcare"], tenant_id=TENANTS["healthcare"]),
            generate_finance(seed=SEEDS["finance"], tenant_id=TENANTS["finance"])]


def holdout2_dataset(ds: Dataset, per_intent: int = 10, seed: int = 2027) -> Dataset:
    """Replace the generator's questions with the second holdout's questions."""
    rng = random.Random(seed)
    walk = _Walk(ds)
    questions: list[Question] = []
    for intent, category, anchors, target, wording, gold_of in INTENTS[ds.domain]:
        pools = [[e["id"] for e in ds.by_label(label)] for _, label in anchors]
        if len(pools) == 1:
            combos = [(a,) for a in pools[0]]
        elif anchors[0][1] == anchors[1][1]:
            combos = list(itertools.combinations(pools[0], 2))
        else:  # medication and condition: only pairs that were actually studied
            combos = sorted({(m, c) for s in ds.by_label("ResearchStudy")
                             for m in walk.fwd([s["id"]], "INVESTIGATES", "Medication")
                             for c in walk.fwd([s["id"]], "INVESTIGATES", "Condition")})
        rng.shuffle(combos)
        taken = 0
        for combo in combos:
            gold = gold_of(walk, *combo)
            if not gold or len(gold) > MAX_GOLD:
                continue
            params = {name: entity for (name, _), entity in zip(anchors, combo, strict=True)}
            text = wording.format(**{k: ds.name_of(v) for k, v in params.items()})
            questions.append(Question(f"y{ds.domain[:3]}-{len(questions):03d}", ds.domain, category, intent,
                                      text, target, params, sorted(gold)))
            taken += 1
            if taken == per_intent:
                break
    ds.questions = questions
    return ds
