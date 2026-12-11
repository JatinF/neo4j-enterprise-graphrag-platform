from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import Any

SYLLABLES = [
    "ra", "zo", "vi", "lex", "dor", "mi", "tan", "qua", "bel", "sor", "ny", "pha", "cel", "tro",
    "gen", "lu", "mar", "kai", "ven", "ox", "pri", "sta", "dex", "fin", "hal", "ion", "jor", "kel",
]


class NameMaker:
    def __init__(self, rng: random.Random):
        self.rng = rng
        self.used: set[str] = set()

    def word(self, n: int = 3) -> str:
        while True:
            w = "".join(self.rng.choice(SYLLABLES) for _ in range(n)).capitalize()
            if w not in self.used:
                self.used.add(w)
                return w


@dataclass
class Question:
    id: str
    domain: str
    category: str  # single_hop | multi_hop | aggregation | comparison
    intent: str
    question: str
    target_label: str
    params: dict[str, Any]
    gold: list[str]


@dataclass
class Dataset:
    tenant_id: str
    domain: str
    entities: list[dict] = field(default_factory=list)  # {label, id, name, props}
    relationships: list[dict] = field(default_factory=list)  # {type, start, end, props}
    documents: list[dict] = field(default_factory=list)  # {id, title, doc_type, text, mentions}
    questions: list[Question] = field(default_factory=list)
    _names: dict[str, str] = field(default_factory=dict, repr=False)

    def add_entity(self, label: str, id: str, name: str, **props: Any) -> str:
        if id in self._names:
            raise ValueError(f"duplicate entity id {id}")
        self.entities.append({"label": label, "id": id, "name": name, "props": props})
        self._names[id] = name
        return id

    def add_rel(self, type: str, start: str, end: str, **props: Any) -> None:
        self.relationships.append({"type": type, "start": start, "end": end, "props": props})

    def add_doc(self, id: str, title: str, doc_type: str, text: str, mentions: list[str]) -> str:
        self.documents.append(
            {"id": id, "title": title, "doc_type": doc_type, "text": text, "mentions": sorted(set(mentions))}
        )
        return id

    def by_label(self, label: str) -> list[dict]:
        return [e for e in self.entities if e["label"] == label]

    def name_of(self, id: str) -> str:
        return self._names[id]

    def stats(self) -> dict[str, int]:
        return {
            "entities": len(self.entities),
            "relationships": len(self.relationships),
            "documents": len(self.documents),
            "questions": len(self.questions),
        }
