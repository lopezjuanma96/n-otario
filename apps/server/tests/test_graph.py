from collections.abc import Iterator

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.checkpoint.memory import InMemorySaver

from notario_server.graphs import build_assistant_graph


def _ok_replies() -> Iterator[AIMessage]:
    # A fresh instance each turn so add_messages appends (shared instances share an
    # id and would be merged instead).
    while True:
        yield AIMessage(content="ok")


async def test_checkpointer_persists_history_across_turns():
    """Two turns on the same thread should accumulate to four messages, proving
    the checkpointer restores prior history (the core memory guarantee)."""
    model = GenericFakeChatModel(messages=_ok_replies())
    graph = build_assistant_graph(
        model, tools=[], system_prompt="test", checkpointer=InMemorySaver()
    )
    config = {"configurable": {"thread_id": "t1"}}

    await graph.ainvoke({"messages": [HumanMessage(content="my name is bob")]}, config)
    result = await graph.ainvoke({"messages": [HumanMessage(content="what is my name?")]}, config)

    # human, ai, human, ai
    assert len(result["messages"]) == 4


async def test_separate_threads_are_isolated():
    model = GenericFakeChatModel(messages=_ok_replies())
    graph = build_assistant_graph(
        model, tools=[], system_prompt="test", checkpointer=InMemorySaver()
    )

    await graph.ainvoke(
        {"messages": [HumanMessage(content="hi")]}, {"configurable": {"thread_id": "a"}}
    )
    result_b = await graph.ainvoke(
        {"messages": [HumanMessage(content="hi")]}, {"configurable": {"thread_id": "b"}}
    )

    # Thread "b" only ever saw its own single turn.
    assert len(result_b["messages"]) == 2
