"""Adapters must expose exactly what the native retriever returns (parity)."""

import pytest

from graphrag_platform.adapters import _texts, build_agent
from graphrag_platform.retrieval.base import Item, RetrievalResult, RetrievedChunk


class StubRetriever:
    def __init__(self, name, items):
        self.name, self._items = name, items

    def retrieve(self, question, tenant, target_label=None):
        return RetrievalResult(self.name, [Item(i, "Policy", f"P {i}") for i in self._items],
                               [RetrievedChunk("c1", "d1", "chunk text", 0.5)])


def test_langchain_parity():
    pytest.importorskip("langchain_core")
    from graphrag_platform.adapters import to_langchain

    native = StubRetriever("text2cypher", ["a", "b"])
    docs = to_langchain(native, "t").invoke("q")
    assert [(d.page_content, d.metadata) for d in docs] == _texts(native.retrieve("q", "t"))


def test_llamaindex_parity():
    pytest.importorskip("llama_index.core")
    from graphrag_platform.adapters import to_llamaindex

    native = StubRetriever("text2cypher", ["a"])
    nodes = to_llamaindex(native, "t").retrieve("q")
    assert [(n.node.text, n.node.metadata) for n in nodes] == _texts(native.retrieve("q", "t"))


def test_langgraph_agent_falls_back_until_grounded():
    pytest.importorskip("langgraph")
    agent = build_agent({"text2cypher": StubRetriever("text2cypher", []),
                         "graph_expand": StubRetriever("graph_expand", ["x"])},
                        lambda q, t, r: {"strategy": r.strategy, "ids": r.ids()})
    out = agent.invoke({"question": "q", "tenant": "t"})
    assert out["answer"] == {"strategy": "graph_expand", "ids": ["x"]} and out["attempts"] == 2
