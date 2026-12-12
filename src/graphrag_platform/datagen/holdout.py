"""Frozen holdout: new wordings for the benchmark intents plus question types the platform has
never had a template, few-shot example or benchmark question for.

This file was committed before the Text2Cypher prompt and retrieval changes it is used to measure.
Do not tune against it: if it is ever used to debug a change, it stops being a holdout and a new
one is needed. It was written by the same author as the platform, so it is frozen, not blind.

Gold answers are computed by walking the generator's own relationship list.
"""

from __future__ import annotations

import copy
import random
from collections import defaultdict
from collections.abc import Callable

from .base import Dataset, Question

REWORDED: dict[str, str] = {
    "study_org": "{study} was carried out under which institute?",
    "pair_studies": "I need every study that looked at both {medication} and {condition}.",
    "med_orgs": "Which institutes have run studies on {medication}?",
    "conflicts": "For {medication} in {condition}, pull the studies on either side of the positive "
                 "versus negative split.",
    "guideline_policies": "{guideline} cites some research reports. What policies cite any of those too?",
    "flagged_neighbourhood": "Starting from the flagged {transaction}, which accounts are within one "
                             "intermediary of it, including the two it touched?",
    "shared_counterparties": "Which other companies deal with at least one counterparty that "
                             "{organization} also deals with?",
    "ownership_customers": "Following the ownership chain upwards from {organization}, which people "
                           "who are bank customers appear?",
    "product_policies": "Under which internal policies does the {product} fall?",
    "alert_evidence": "Give me the evidence on file for {alert}.",
}


class _Walk:
    def __init__(self, ds: Dataset):
        self.label = {e["id"]: e["label"] for e in ds.entities}
        self.props = {e["id"]: e["props"] for e in ds.entities}
        self.out: dict[tuple[str, str], set[str]] = defaultdict(set)
        self.inn: dict[tuple[str, str], set[str]] = defaultdict(set)
        for r in ds.relationships:
            self.out[(r["start"], r["type"])].add(r["end"])
            self.inn[(r["end"], r["type"])].add(r["start"])

    def fwd(self, ids, rel: str, label: str | None = None) -> set[str]:
        return {t for i in ids for t in self.out.get((i, rel), ()) if label is None or self.label[t] == label}

    def back(self, ids, rel: str, label: str | None = None) -> set[str]:
        return {s for i in ids for s in self.inn.get((i, rel), ()) if label is None or self.label[s] == label}

    def descendants(self, start: str) -> set[str]:
        seen: set[str] = set()
        frontier = {start}
        while frontier:
            frontier = self.fwd(frontier, "OWNS", "Organization") - seen
            seen |= frontier
        return seen


# (intent, category, anchor label, parameter name, target label, wording, gold function)
NEW_INTENTS: dict[str, list[tuple[str, str, str, str, str, str, Callable]]] = {
    "healthcare": [
        ("condition_symptoms", "single_hop", "Condition", "condition", "Symptom",
         "What symptoms are recorded for {condition}?",
         lambda w, a: w.fwd([a], "HAS_SYMPTOM")),
        ("medication_conditions", "single_hop", "Medication", "medication", "Condition",
         "What has {medication} been investigated as a treatment for?",
         lambda w, a: w.fwd([a], "INVESTIGATED_FOR")),
        ("guideline_documents", "single_hop", "ClinicalGuideline", "guideline", "ResearchDocument",
         "Which research reports does {guideline} cite?",
         lambda w, a: w.fwd([a], "REFERENCES")),
        ("organization_policies", "single_hop", "Organization", "organization", "Policy",
         "Which policies apply to {organization}?",
         lambda w, a: w.back([a], "GOVERNS")),
        ("study_providers", "multi_hop", "ResearchStudy", "study", "Provider",
         "Which clinicians are affiliated with the institute behind {study}?",
         lambda w, a: w.back(w.back([a], "CONDUCTS"), "AFFILIATED_WITH")),
        ("organization_medications", "multi_hop", "Organization", "organization", "Medication",
         "Which medications has {organization} studied?",
         lambda w, a: w.fwd(w.fwd([a], "CONDUCTS"), "INVESTIGATES", "Medication")),
        ("positive_studies", "comparison", "Medication", "medication", "ResearchStudy",
         "Which studies of {medication} reported a positive outcome?",
         lambda w, a: {s for s in w.back([a], "INVESTIGATES")
                       if any(w.props[f]["direction"] == "positive" for f in w.fwd([s], "REPORTS"))}),
        ("organization_studies", "aggregation", "Organization", "organization", "ResearchStudy",
         "List all research run by {organization}.",
         lambda w, a: w.fwd([a], "CONDUCTS")),
    ],
    "finance": [
        ("alert_subject", "single_hop", "RiskAlert", "alert", "Account",
         "Which account was {alert} raised against?",
         lambda w, a: w.fwd([a], "CONCERNS", "Account")),
        ("policy_products", "single_hop", "Policy", "policy", "Product",
         "Which products fall within the scope of {policy}?",
         lambda w, a: w.fwd([a], "GOVERNS")),
        ("organization_accounts", "single_hop", "Organization", "organization", "Account",
         "Which accounts does {organization} hold?",
         lambda w, a: w.fwd([a], "OWNS", "Account")),
        ("organization_counterparties", "aggregation", "Organization", "organization", "Counterparty",
         "Name the external parties {organization} has traded with.",
         lambda w, a: w.fwd([a], "TRANSACTS_WITH")),
        ("product_requirements", "multi_hop", "Product", "product", "Requirement",
         "What compliance requirements reach the {product} through its policies?",
         lambda w, a: w.fwd(w.back([a], "GOVERNS"), "IMPLEMENTS")),
        ("regulation_policies", "multi_hop", "Regulation", "regulation", "Policy",
         "Which policies implement anything required by {regulation}?",
         lambda w, a: w.back(w.fwd([a], "DEFINES"), "IMPLEMENTS")),
        ("subsidiaries", "multi_hop", "Organization", "organization", "Organization",
         "Which companies sit underneath {organization}, directly or indirectly?",
         lambda w, a: w.descendants(a)),
    ],
}

MAX_GOLD = 30  # list questions with larger answers are skipped


def holdout_dataset(ds: Dataset, per_new_intent: int = 8, per_reworded_intent: int = 6,
                    seed: int = 1009) -> Dataset:
    """A copy of ds whose questions are the holdout set. Every question id ends in -h or starts with x."""
    rng = random.Random(seed)
    walk = _Walk(ds)
    out = copy.copy(ds)
    out.questions = []

    by_intent: dict[str, list[Question]] = defaultdict(list)
    for q in ds.questions:
        by_intent[q.intent].append(q)
    for intent, qs in by_intent.items():
        for q in rng.sample(qs, min(per_reworded_intent, len(qs))):
            names = {k: ds.name_of(v) for k, v in q.params.items()}
            out.questions.append(Question(q.id + "-h", q.domain, q.category, intent,
                                          REWORDED[intent].format(**names), q.target_label, q.params, q.gold))

    n = 0
    for intent, category, anchor, param, target, wording, gold_of in NEW_INTENTS[ds.domain]:
        anchors = [e["id"] for e in ds.by_label(anchor)]
        rng.shuffle(anchors)
        taken = 0
        for a in anchors:
            gold = gold_of(walk, a)
            if not gold or len(gold) > MAX_GOLD:
                continue
            out.questions.append(Question(f"x{ds.domain[:3]}-{n:03d}", ds.domain, category, intent,
                                          wording.format(**{param: ds.name_of(a)}), target, {param: a},
                                          sorted(gold)))
            n += 1
            taken += 1
            if taken == per_new_intent:
                break
    return out
