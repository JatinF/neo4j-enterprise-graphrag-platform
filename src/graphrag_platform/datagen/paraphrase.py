"""Held-out phrasings for every benchmark intent.

None of these match the Text2Cypher template patterns (asserted in tests), so they measure how the
platform generalises to wording it was not built around: routing fallbacks and LLM-generated Cypher.
"""

from __future__ import annotations

import copy
import random

from .base import Dataset, Question

PARAPHRASES: dict[str, list[str]] = {
    "study_org": ["Who is running {study}?", "Name the institution behind {study}."],
    "pair_studies": ["List the trials examining {medication} in patients with {condition}.",
                     "Find research on {medication} as a therapy for {condition}."],
    "med_orgs": ["Name every institution with a trial involving {medication}.",
                 "Where is {medication} being studied?"],
    "conflicts": ["Do the studies of {medication} for {condition} disagree on outcomes? Which ones?",
                  "Show trials of {medication} in {condition} with contradictory results."],
    "guideline_policies": ["Find policies citing any of the reports that {guideline} relies on.",
                           "Which governance documents share sources with {guideline}?"],
    "flagged_neighbourhood": ["Show all accounts linked, directly or through one intermediary account, to {transaction}.",
                              "Map the account network around the suspicious {transaction}."],
    "shared_counterparties": ["Who else trades with the same counterparties as {organization}?",
                              "Find firms with overlapping counterparties to {organization}."],
    "ownership_customers": ["Trace the ultimate beneficial owners among customers of {organization}.",
                            "Who are the individual customers sitting above {organization} in the ownership tree?"],
    "product_policies": ["What governance documents apply to {product}?",
                         "List the rules that cover the {product} offering."],
    "alert_evidence": ["List the documents backing {alert}.", "Why was {alert} raised? Show the supporting files."],
}


def paraphrase_dataset(ds: Dataset, seed: int = 21) -> Dataset:
    rng = random.Random(seed)
    out = copy.copy(ds)
    out.questions = []
    for q in ds.questions:
        tpl = rng.choice(PARAPHRASES[q.intent])
        names = {k: ds.name_of(v) for k, v in q.params.items()}
        out.questions.append(Question(q.id + "-u", q.domain, q.category, q.intent, tpl.format(**names),
                                      q.target_label, q.params, q.gold))
    return out
