"""Deterministic scoring of free-text answers against the generator's entity names."""

from __future__ import annotations

import re

from ..datagen.base import Dataset
from ..models import canonicalize

# class words that prefix synthetic names; an answer may drop them ("Jordexhal-17" for "Study Jordexhal-17")
_PREFIXES = ("study ", "customer ", "policy ", "research policy ", "medication ", "condition ", "symptom ",
             "evidence ", "account ", "counterparty ", "requirement ", "guideline ", "dr ", "report on study ")


def aliases(name: str) -> set[str]:
    full = canonicalize(name)
    out = {full}
    for p in _PREFIXES:
        if full.startswith(p):
            rest = full[len(p):]
            if len(rest) >= 6:
                out.add(rest)
    return out


def mentioned(text: str, names: list[str]) -> list[str]:
    """Names (or their prefix-less form) that occur in text as whole words."""
    t = canonicalize(text)
    return [n for n in names
            if any(re.search(rf"(?<![\w-]){re.escape(a)}(?![\w-])", t) for a in aliases(n))]


def label_names(ds: Dataset, label: str) -> list[str]:
    return [e["name"] for e in ds.by_label(label)]


def score_answer(answer: str, gold: list[str], universe: list[str], question: str, context: str = "") -> dict:
    """Precision, recall and F1 of the entities an answer names, over every entity of the asked-for class.

    Entities already named in the question are not counted as predictions. With a context,
    "grounding" is the share of named entities that the context also contains.
    """
    asked = set(mentioned(question, universe))
    predicted = [n for n in mentioned(answer, universe) if n not in asked or n in gold]
    hits = [n for n in predicted if n in gold]
    recall = len(hits) / len(gold) if gold else 0.0
    precision = len(hits) / len(predicted) if predicted else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    out = {"answer_recall": recall, "answer_precision": precision, "answer_f1": f1}
    if context:
        in_context = set(mentioned(context, predicted))
        out["grounding"] = len(in_context) / len(predicted) if predicted else 1.0
    return out
