"""Framework adapters: the *same* native retrievers exposed to LangChain and LlamaIndex,
plus a LangGraph agent (plan -> retrieve -> ground-check -> answer).

One retrieval engine, many integrations. The adapters add no retrieval logic of their own,
which the parity test (tests/unit/test_adapters.py) asserts.
"""

from __future__ import annotations

from typing import Any, TypedDict

from .retrieval.base import RetrievalResult


def _texts(res: RetrievalResult) -> list[tuple[str, dict]]:
    out = [(f"{i.name} ({i.label})", {"id": i.id, "label": i.label, "score": i.score, "evidence": i.evidence,
                                      "strategy": res.strategy}) for i in res.items]
    out += [(c.text, {"chunk_id": c.chunk_id, "document_id": c.document_id, "score": c.score,
                      "strategy": res.strategy}) for c in res.chunks]
    return out


def to_langchain(retriever: Any, tenant: str, target_label: str | None = None):
    from langchain_core.callbacks import CallbackManagerForRetrieverRun
    from langchain_core.documents import Document
    from langchain_core.retrievers import BaseRetriever

    class Neo4jGraphRAGRetriever(BaseRetriever):
        def _get_relevant_documents(self, query: str, *, run_manager: CallbackManagerForRetrieverRun):
            res = retriever.retrieve(query, tenant, target_label)
            return [Document(page_content=t, metadata=m) for t, m in _texts(res)]

    return Neo4jGraphRAGRetriever()


def to_llamaindex(retriever: Any, tenant: str, target_label: str | None = None):
    from llama_index.core.retrievers import BaseRetriever
    from llama_index.core.schema import NodeWithScore, QueryBundle, TextNode

    class Neo4jGraphRAGLlamaRetriever(BaseRetriever):
        def _retrieve(self, query_bundle: QueryBundle):
            res = retriever.retrieve(query_bundle.query_str, tenant, target_label)
            return [NodeWithScore(node=TextNode(text=t, metadata=m), score=float(m.get("score", 1.0)))
                    for t, m in _texts(res)]

    return Neo4jGraphRAGLlamaRetriever()


class AgentState(TypedDict, total=False):
    question: str
    tenant: str
    target_label: str | None
    attempts: int
    strategy: str
    result: RetrievalResult
    grounded: bool
    answer: dict


def build_agent(retrievers: dict[str, Any], answer_fn, max_attempts: int = 2):
    """LangGraph state machine. `retrievers` maps strategy name -> retriever, tried in order
    until the grounding check passes. `answer_fn(question, tenant, result) -> dict`."""
    from langgraph.graph import END, StateGraph

    order = list(retrievers)

    def plan(state: AgentState) -> AgentState:
        i = state.get("attempts", 0)
        return {"strategy": order[min(i, len(order) - 1)]}

    def retrieve(state: AgentState) -> AgentState:
        r = retrievers[state["strategy"]]
        return {"result": r.retrieve(state["question"], state["tenant"], state.get("target_label")),
                "attempts": state.get("attempts", 0) + 1}

    def ground_check(state: AgentState) -> AgentState:
        return {"grounded": bool(state["result"].items)}

    def answer(state: AgentState) -> AgentState:
        return {"answer": answer_fn(state["question"], state["tenant"], state["result"])}

    def route(state: AgentState) -> str:
        if state["grounded"] or state["attempts"] >= min(max_attempts + 1, len(order)):
            return "answer"
        return "plan"

    g = StateGraph(AgentState)
    g.add_node("plan", plan)
    g.add_node("retrieve", retrieve)
    g.add_node("ground_check", ground_check)
    g.add_node("answer", answer)
    g.set_entry_point("plan")
    g.add_edge("plan", "retrieve")
    g.add_edge("retrieve", "ground_check")
    g.add_conditional_edges("ground_check", route, {"answer": "answer", "plan": "plan"})
    g.add_edge("answer", END)
    return g.compile()
