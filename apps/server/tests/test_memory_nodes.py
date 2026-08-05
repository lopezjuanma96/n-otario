"""Tests for the M2 long-term memory nodes.

Fully offline: in-memory store + the keyword embedding + a GenericFakeChatModel.
Covers the recall node, the memorize node, and the headline capability — a fact
learned in one conversation being recalled in a *different* one.
"""

from __future__ import annotations

from collections.abc import Iterator

from _fakes import EMBED_DIMS, KeywordEmbeddings
from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import MessagesState
from langgraph.store.memory import InMemoryStore

from notario_server.graphs import build_assistant_graph
from notario_server.graphs.memory_nodes import (
    MEMORY_NAMESPACE,
    SUMMARY_NAMESPACE,
    make_memorize_node,
    make_recall_node,
    make_summarize_node,
)
from notario_server.memory import open_store
from notario_server.settings import Settings


def _store_settings() -> Settings:
    return Settings(store="memory", embed_dims=EMBED_DIMS)


async def test_recall_node_returns_relevant_memory() -> None:
    async with open_store(_store_settings(), KeywordEmbeddings()) as store:
        namespace = (MEMORY_NAMESPACE, "default")
        await store.aput(namespace, "1", {"text": "the user loves coffee"})
        await store.aput(namespace, "2", {"text": "the user has a dog"})

        recall = make_recall_node(store, "default", limit=1)
        out = await recall({"messages": [HumanMessage(content="what coffee do they like?")]})

        assert "coffee" in out["recalled"]
        assert "dog" not in out["recalled"]


async def test_recall_node_empty_when_no_user_message() -> None:
    async with open_store(_store_settings(), KeywordEmbeddings()) as store:
        recall = make_recall_node(store, "default", limit=5)

        out = await recall({"messages": [AIMessage(content="hello")]})

        assert out == {"recalled": ""}


async def test_memorize_node_writes_extracted_facts() -> None:
    # No index needed: we read the writes back with a non-vector listing search.
    store = InMemoryStore()
    model = GenericFakeChatModel(
        messages=iter([AIMessage(content="- The user's name is Sam\n- The user loves coffee")])
    )
    memorize = make_memorize_node(store, model, "default")

    await memorize({"messages": [HumanMessage(content="Hi, I'm Sam and I love coffee")]})

    items = await store.asearch((MEMORY_NAMESPACE, "default"))
    texts = {item.value["text"] for item in items}
    assert texts == {"The user's name is Sam", "The user loves coffee"}


async def test_memorize_node_stores_nothing_on_none() -> None:
    store = InMemoryStore()
    model = GenericFakeChatModel(messages=iter([AIMessage(content="NONE")]))
    memorize = make_memorize_node(store, model, "default")

    await memorize({"messages": [HumanMessage(content="what time is it?")]})

    assert await store.asearch((MEMORY_NAMESPACE, "default")) == []


def _turn_replies() -> Iterator[AIMessage]:
    # Per turn the graph makes two model calls: the agent reply, then the memorize
    # extraction. Turn 1 learns the coffee fact; turn 2 needs nothing new.
    yield AIMessage(content="Nice to meet you!")
    yield AIMessage(content="- the user loves coffee")
    yield AIMessage(content="You enjoy coffee.")
    yield AIMessage(content="NONE")


async def test_memorize_uses_the_utility_model_when_provided() -> None:
    async with open_store(_store_settings(), KeywordEmbeddings()) as store:
        # The agent model must never emit a fact; only the utility model does. If
        # the fact lands in the store, memorize routed to the utility model.
        agent_model = GenericFakeChatModel(messages=iter([AIMessage(content="Sure!")]))
        utility_model = GenericFakeChatModel(
            messages=iter([AIMessage(content="- the user loves coffee")])
        )
        graph = build_assistant_graph(
            agent_model,
            tools=[],
            system_prompt="test",
            checkpointer=InMemorySaver(),
            store=store,
            utility_model=utility_model,
        )

        await graph.ainvoke(
            {"messages": [HumanMessage(content="I love coffee")]},
            {"configurable": {"thread_id": "t1"}},
        )

        items = await store.asearch((MEMORY_NAMESPACE, "default"))
        assert {item.value["text"] for item in items} == {"the user loves coffee"}


async def test_fact_learned_in_one_conversation_is_recalled_in_another() -> None:
    async with open_store(_store_settings(), KeywordEmbeddings()) as store:
        model = GenericFakeChatModel(messages=_turn_replies())
        graph = build_assistant_graph(
            model,
            tools=[],
            system_prompt="test",
            checkpointer=InMemorySaver(),
            store=store,
        )

        # Conversation A: the user shares a durable fact.
        await graph.ainvoke(
            {"messages": [HumanMessage(content="I love coffee")]},
            {"configurable": {"thread_id": "conv-a"}},
        )

        # Conversation B (fresh thread): recall should surface the fact from A.
        result = await graph.ainvoke(
            {"messages": [HumanMessage(content="what coffee should I get")]},
            {"configurable": {"thread_id": "conv-b"}},
        )

        assert "coffee" in result["recalled"]


async def test_summarize_node_writes_on_interval() -> None:
    store = InMemoryStore()
    model = GenericFakeChatModel(messages=iter([AIMessage(content="Chatted about coffee.")]))
    summarize = make_summarize_node(store, model, "default", interval=1)

    state: MessagesState = {"messages": [HumanMessage(content="hi"), AIMessage(content="hello")]}
    await summarize(state, {"configurable": {"thread_id": "s1"}})

    items = await store.asearch((SUMMARY_NAMESPACE, "default"))
    assert len(items) == 1
    assert items[0].key == "s1"
    assert items[0].value == {"text": "Chatted about coffee.", "session_id": "s1"}


async def test_summarize_node_skips_off_interval() -> None:
    store = InMemoryStore()
    model = GenericFakeChatModel(messages=iter([AIMessage(content="should not be stored")]))
    summarize = make_summarize_node(store, model, "default", interval=4)

    # Only one user turn, so 1 % 4 != 0 — no summary, no model call.
    state: MessagesState = {"messages": [HumanMessage(content="hi"), AIMessage(content="hello")]}
    out = await summarize(state, {"configurable": {"thread_id": "s1"}})

    assert out == {}
    assert await store.asearch((SUMMARY_NAMESPACE, "default")) == []


def _summary_turn_replies() -> Iterator[AIMessage]:
    # summary_interval=2: turn 1 skips summarize; turn 2 (2 % 2 == 0) runs it.
    yield AIMessage(content="Hello!")  # agent, turn 1
    yield AIMessage(content="NONE")  # memorize, turn 1
    yield AIMessage(content="Sure thing.")  # agent, turn 2
    yield AIMessage(content="NONE")  # memorize, turn 2
    yield AIMessage(content="The user chatted about coffee plans.")  # summarize, turn 2


async def test_graph_summarizes_every_interval() -> None:
    async with open_store(_store_settings(), KeywordEmbeddings()) as store:
        model = GenericFakeChatModel(messages=_summary_turn_replies())
        graph = build_assistant_graph(
            model,
            tools=[],
            system_prompt="test",
            checkpointer=InMemorySaver(),
            store=store,
            summary_interval=2,
        )
        config: RunnableConfig = {"configurable": {"thread_id": "sess-1"}}

        await graph.ainvoke({"messages": [HumanMessage(content="hi")]}, config)
        await graph.ainvoke({"messages": [HumanMessage(content="tell me more")]}, config)

        summaries = await store.asearch((SUMMARY_NAMESPACE, "default"))
        assert len(summaries) == 1
        assert summaries[0].key == "sess-1"
        assert "coffee" in summaries[0].value["text"]
