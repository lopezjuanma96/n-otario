"""The conversational assistant graph.

A minimal ReAct-style loop built by hand (rather than ``create_react_agent``) so we
keep full control of the system prompt, tool routing, and — importantly — can build
the graph with *no* tools and a fake model in tests, without requiring ``bind_tools``.

Token streaming is handled by the caller via ``graph.astream(..., stream_mode="messages")``:
LangGraph captures the model's streamed chunks from inside the ``agent`` node.
"""

from __future__ import annotations

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import SystemMessage
from langchain_core.tools import BaseTool
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import ToolNode


def build_assistant_graph(
    model: BaseChatModel,
    tools: list[BaseTool],
    *,
    system_prompt: str,
    checkpointer: BaseCheckpointSaver | None = None,
) -> CompiledStateGraph:
    """Compile the assistant graph.

    Args:
        model: any LangChain chat model.
        tools: tools to expose; pass ``[]`` to disable the tool loop entirely.
        system_prompt: prepended to every model call.
        checkpointer: persistence backend; the ``thread_id`` in the run config
            selects the conversation (= session).
    """
    bound = model.bind_tools(tools) if tools else model

    async def agent(state: MessagesState) -> dict:
        messages = [SystemMessage(content=system_prompt), *state["messages"]]
        response = await bound.ainvoke(messages)
        return {"messages": [response]}

    def route(state: MessagesState) -> str:
        last = state["messages"][-1]
        if tools and getattr(last, "tool_calls", None):
            return "tools"
        return END

    builder = StateGraph(MessagesState)
    builder.add_node("agent", agent)
    builder.add_edge(START, "agent")

    if tools:
        builder.add_node("tools", ToolNode(tools))
        builder.add_edge("tools", "agent")
        builder.add_conditional_edges("agent", route, {"tools": "tools", END: END})
    else:
        builder.add_edge("agent", END)

    return builder.compile(checkpointer=checkpointer)
