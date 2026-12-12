"""R3 graph expansion, R4 Text2Cypher (templates + guarded LLM), R6 router."""

from __future__ import annotations

import re
import time

from ..db import Graph
from ..embeddings import Embedder
from ..guardrails import GuardrailViolation, check_cypher, check_plan
from ..llm import LLM, NoLLM, strip_code_fence
from ..ontology import DOMAINS, schema_text
from .base import Item, RetrievalResult, items_from_chunks
from .direction import fix_directions
from .linking import link_entities
from .search import HybridRetriever
from .templates import TEMPLATES, bind_params, match_template


def _rel_filter(domain: str) -> str:
    # relationship names come from the ontology allow-list, never from user input
    return "|".join(sorted({r.name for r in DOMAINS[domain].relationships}))


# questions that ask where the evidence disagrees
_DISAGREEMENT = re.compile(r"\b(conflict\w*|disagree\w*|contradict\w*)\b", re.IGNORECASE)

DIRECTION_CYPHER = """
UNWIND $ids AS sid
MATCH (s:ResearchStudy {tenant_id: $tenant, id: sid})-[:REPORTS]->(f:Finding)
RETURN s.id AS id, collect(DISTINCT f.direction) AS directions
"""


def keep_disagreeing(items: list[Item], directions: dict[str, list[str]]) -> list[Item]:
    """When studies report both positive and negative outcomes, keep the ones that take a side and
    record which side as evidence; otherwise there is nothing to separate and items are unchanged."""
    sides = {d for i in items for d in directions.get(i.id, [])}
    if not {"positive", "negative"} <= sides:
        return items
    out = []
    for i in items:
        took = [d for d in directions.get(i.id, []) if d in ("positive", "negative")]
        if took:
            out.append(Item(i.id, i.label, i.name, i.score, [*i.evidence, *took]))
    return out


class GraphExpandRetriever:
    """Local search: link entities in the question (falling back to entities mentioned in
    hybrid-retrieved chunks), then traverse the domain graph to the nearest target nodes.

    When the question names several entities, targets that are nearest to all of them win over
    targets near only one ("conditions both drugs were studied for")."""

    name = "graph_expand"

    def __init__(self, graph: Graph, embedder: Embedder, domain: str, max_hops: int = 3):
        self.graph, self.embedder, self.domain, self.max_hops = graph, embedder, domain, max_hops
        self.hybrid = HybridRetriever(graph, embedder, k=5)

    def cypher(self) -> str:
        return f"""
UNWIND $seeds AS sid
MATCH (s:Entity {{tenant_id: $tenant, id: sid}})
MATCH p = (s)-[:{_rel_filter(self.domain)}*1..{int(self.max_hops)}]-(t:Entity)
WHERE t.tenant_id = $tenant AND t.entity_type = $label AND t.id <> s.id
WITH s, t, min(length(p)) AS d
WITH s, collect({{t: t, d: d}}) AS reached, min(d) AS nearest
UNWIND reached AS c
WITH s, c, nearest
WHERE NOT $shared OR c.d = nearest
WITH c.t AS t, min(c.d) AS hops, count(DISTINCT s) AS support, collect(DISTINCT s.id) AS seeds
WITH collect({{t: t, hops: hops, support: support, seeds: seeds}}) AS rows, min(hops) AS best,
     max(support) AS most
UNWIND rows AS r
WITH r, best, most
WHERE CASE WHEN $shared AND most > 1 THEN r.support = most ELSE r.hops = best END
RETURN r.t.id AS id, r.t.name AS name, r.t.entity_type AS label,
       toFloat(r.support) / r.hops AS score, r.seeds AS evidence
ORDER BY score DESC
LIMIT 200
""".strip()

    def retrieve(self, question: str, tenant: str, target_label: str | None = None) -> RetrievalResult:
        t0 = time.perf_counter()
        linked = link_entities(self.graph, tenant, question)
        seeds = [e["id"] for e in linked]
        res = RetrievalResult(self.name, linked_entities=linked)
        if not seeds:
            h = self.hybrid.retrieve(question, tenant, None)
            seeds = [i.id for i in h.items[:5]]
            res.chunks = h.chunks
            res.warnings.append("no linked entities; seeded from hybrid retrieval")
        if target_label and seeds:
            q = self.cypher()
            # only entities the question names are required jointly, not ones guessed from search
            rows = self.graph.read(q, seeds=seeds, tenant=tenant, label=target_label, shared=len(linked) > 1)
            res.items = [Item(r["id"], r["label"], r["name"], float(r["score"]), r["evidence"]) for r in rows]
            res.cypher.append(q)
            if res.items and target_label == "ResearchStudy" and _DISAGREEMENT.search(question):
                found = self.graph.read(DIRECTION_CYPHER, ids=[i.id for i in res.items], tenant=tenant)
                res.items = keep_disagreeing(res.items, {r["id"]: r["directions"] for r in found})
        res.latency_ms = (time.perf_counter() - t0) * 1000
        return res


RESOLVE_CYPHER = """
MATCH (e:Entity {tenant_id: $tenant}) WHERE e.id IN $ids
RETURN e.id AS id, e.name AS name, e.entity_type AS label
"""


def contract_problem(rows: list[dict]) -> str | None:
    """Why an executed query does not answer in the shape callers need, or None."""
    if not rows:
        return ("The query ran but returned no rows. Check relationship directions, node labels and "
                "property values against the schema.")
    if "id" not in rows[0]:
        return (f"The result columns were {sorted(rows[0])}. Return exactly these column names: id, name, "
                "label, evidence, with one row per entity that answers the question.")
    return None


def _literal_ids(t) -> str:
    """Few-shot Cypher with id parameters shown as literals, since the model is only given $tenant."""
    cypher = t.cypher
    for name, label in t.params.items():
        cypher = re.sub(rf"\${name}\b", f"'<{label} id>'", cypher)
    return cypher


class Text2CypherRetriever:
    name = "text2cypher"

    def __init__(self, graph: Graph, domain: str, llm: LLM | None = None, max_rows: int = 200,
                 use_templates: bool = True, exclude_intents: tuple[str, ...] = ()):
        self.graph, self.domain, self.llm, self.max_rows = graph, domain, llm or NoLLM(), max_rows
        # use_templates=False forces LLM generation; exclude_intents removes few-shot examples
        # (leave-one-intent-out evaluation, so the model cannot copy the answer pattern).
        self.use_templates, self.exclude_intents = use_templates, set(exclude_intents)

    def retrieve(self, question: str, tenant: str, target_label: str | None = None) -> RetrievalResult:
        t0 = time.perf_counter()
        res = RetrievalResult(self.name)
        linked = link_entities(self.graph, tenant, question)
        res.linked_entities = linked
        tpl = match_template(question, self.domain) if self.use_templates else None
        params = bind_params(tpl, linked) if tpl else None
        if tpl and params is not None:
            res.intent = tpl.intent
            guarded = check_cypher(tpl.cypher, max_rows=self.max_rows)
            res.warnings += guarded.warnings
            rows = self.graph.read(guarded.cypher, tenant=tenant, **params)
            res.cypher.append(guarded.cypher)
        elif not isinstance(self.llm, NoLLM):
            res.intent = "llm_generated"
            rows = self._llm_query(question, tenant, linked, res)
        else:
            res.warnings.append("no template matched and no LLM configured")
            rows = []
        res.items = [Item(r["id"], r.get("label", ""), r.get("name", ""), 1.0,
                          [str(x) for x in (r.get("evidence") or [])]) for r in rows if r.get("id")]
        if res.intent == "llm_generated":
            res.items = self._resolve(res.items, tenant)
        if target_label:
            res.items = [i for i in res.items if i.label == target_label] or res.items
        res.latency_ms = (time.perf_counter() - t0) * 1000
        return res

    def _resolve(self, items: list[Item], tenant: str) -> list[Item]:
        """Take names and classes of model-returned ids from the graph; ids that are not this
        tenant's entities are dropped, and each entity is listed once."""
        if not items:
            return []
        found = {r["id"]: r for r in self.graph.read(RESOLVE_CYPHER, tenant=tenant,
                                                     ids=[str(i.id) for i in items])}
        out: dict[str, Item] = {}
        for i in items:
            row = found.get(str(i.id))
            if row and row["id"] not in out:
                out[row["id"]] = Item(row["id"], row["label"], row["name"], i.score, i.evidence)
        return list(out.values())

    def build_prompt(self, question: str, linked: list[dict]) -> str:
        examples = "\n\n".join(f"Question: {t.example}\nCypher:\n{_literal_ids(t)}"
                               for t in TEMPLATES
                               if t.domain == self.domain and t.intent not in self.exclude_intents)
        ents = "\n".join(f"- {e['name']} ({e['label']}) id={e['id']}" for e in linked) or "- none"
        return (f"{schema_text(self.domain)}\n\nRules: read-only; filter every anchored node with "
                f"tenant_id = $tenant; return columns id, name, label, evidence, one row per entity of the "
                "kind the question asks for (not the entity it mentions). $tenant is the ONLY parameter: "
                "write entity ids as string literals copied from Linked entities. Variable-length paths need "
                "an upper bound, for example *1..5. Follow the relationship directions listed above.\n\n"
                f"Examples:\n{examples}\n\nLinked entities:\n{ents}\n\nQuestion: {question}\nCypher:")

    def _llm_query(self, question: str, tenant: str, linked: list[dict], res: RetrievalResult) -> list[dict]:
        system = "You translate questions into a single read-only Neo4j Cypher query. Output only Cypher."
        prompt = self.build_prompt(question, linked)
        feedback = ""
        for attempt in range(3):
            res.attempts = attempt + 1
            text = strip_code_fence(self.llm.complete(system, prompt + feedback))
            try:
                text = fix_directions(text, self.domain, {e["id"]: e["label"] for e in linked})
                guarded = check_cypher(text, max_rows=self.max_rows)
                check_plan(self.graph.explain(guarded.cypher, tenant=tenant))
                rows = self.graph.read(guarded.cypher, tenant=tenant)
                problem = contract_problem(rows)
                if problem and attempt < 2:
                    res.warnings.append(f"retry: {problem[:120]}")
                    feedback = f"\n\nPrevious query:\n{text}\nProblem: {problem}\nCypher:"
                    continue
                res.cypher.append(guarded.cypher)  # recorded only once it has actually run
                return rows
            except GuardrailViolation as e:
                res.warnings.append(f"guardrail: {e}")
                res.guardrail_codes.append(e.code)
                if e.code in ("WRITE_CLAUSE", "PROCEDURE", "MULTI_STATEMENT", "SUBQUERY"):
                    return []  # never retry around a security violation
                feedback = f"\n\nPrevious query:\n{text}\nProblem: {e}\nCypher:"
            except Exception as e:  # syntax / runtime error -> self-repair
                feedback = f"\n\nPrevious query:\n{text}\nProblem: {str(e)[:500]}\nCypher:"
                res.warnings.append(f"repair: {str(e)[:120]}")
        return []


class RouterRetriever:
    """R6: intent routing with fallback. Text2Cypher when a template/LLM applies, else
    graph expansion, else hybrid RAG."""

    name = "graphrag_router"

    def __init__(self, graph: Graph, embedder: Embedder, domain: str, llm: LLM | None = None):
        self.t2c = Text2CypherRetriever(graph, domain, llm)
        self.expand = GraphExpandRetriever(graph, embedder, domain)
        self.hybrid = HybridRetriever(graph, embedder)

    def retrieve(self, question: str, tenant: str, target_label: str | None = None) -> RetrievalResult:
        t0 = time.perf_counter()
        for r in (self.t2c, self.expand):
            res = r.retrieve(question, tenant, target_label)
            if res.items:
                break
        else:
            res = self.hybrid.retrieve(question, tenant, target_label)
            res.items = items_from_chunks(res.chunks, target_label)
        res.warnings.append(f"routed_to={res.strategy}")
        res.strategy = self.name
        res.latency_ms = (time.perf_counter() - t0) * 1000
        return res
