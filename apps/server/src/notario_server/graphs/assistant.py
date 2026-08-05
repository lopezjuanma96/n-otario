"""The conversational assistant graph.

A minimal ReAct-style loop built by hand (rather than ``create_react_agent``) so we
keep full control of the system prompt, tool routing, and — importantly — can build
the graph with *no* tools and a fake model in tests, without requiring ``bind_tools``.

When a long-term memory ``store`` is provided, two nodes bracket the agent (M2):
``recall`` injects relevant memories into the system prompt before the agent runs,
and ``memorize`` extracts durable user facts afterwards. With ``store=None`` the
graph is the plain M1 loop.

Token streaming is handled by the caller via ``graph.astream(..., stream_mode="messages")``:
LangGraph captures the model's streamed chunks from inside the ``agent`` node. The
caller must filter to the ``agent`` node so the ``memorize`` extraction call does not
leak to the client.
"""

from __future__ import annotations

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import SystemMessage
from langchain_core.tools import BaseTool
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, MessagesState, StateGraph
from langgraph.graph.state import CompiledStateGraph
from langgraph.prebuilt import ToolNode
from langgraph.store.base import BaseStore

from .memory_nodes import make_memorize_node, make_recall_node, make_summarize_node


class AssistantState(MessagesState):
    """Conversation messages plus the memories recalled for the current turn."""

    recalled: str


def build_assistant_graph(
    model: BaseChatModel,
    tools: list[BaseTool],
    *,
    system_prompt: str,
    checkpointer: BaseCheckpointSaver | None = None,
    store: BaseStore | None = None,
    utility_model: BaseChatModel | None = None,
    user_id: str = "default",
    recall_limit: int = 5,
    summary_interval: int = 0,
) -> CompiledStateGraph:
    """Compile the assistant graph.

    Args:
        model: any LangChain chat model.
        tools: tools to expose; pass ``[]`` to disable the tool loop entirely.
        system_prompt: prepended to every model call.
        checkpointer: persistence backend; the ``thread_id`` in the run config
            selects the conversation (= session).
        store: long-term memory store. When provided, ``recall``/``memorize`` nodes
            are wired in; when ``None`` the graph is the plain M1 loop.
        utility_model: small/fast model for the ``memorize`` extraction (and later
            summarization). Falls back to ``model`` when ``None``.
        user_id: namespace for this user's memories in the store.
        recall_limit: max memories injected into the prompt per turn.
        summary_interval: summarize the conversation every N user turns (requires a
            store); ``0`` disables summarization.
    """
    bound = model.bind_tools(tools) if tools else model
    background_model = utility_model or model

    async def agent(state: AssistantState) -> dict:
        prompt = system_prompt
        recalled = state.get("recalled", "")
        if recalled:
            prompt = (
                f"{system_prompt}\n\n" f"Relevant things you remember about the user:\n{recalled}"
            )
        messages = [SystemMessage(content=prompt), *state["messages"]]
        response = await bound.ainvoke(messages)
        return {"messages": [response]}

    # After the agent replies (no more tool calls), either finish or memorize first.
    after_agent = "memorize" if store is not None else END

    def route(state: AssistantState) -> str:
        last = state["messages"][-1]
        if tools and getattr(last, "tool_calls", None):
            return "tools"
        return after_agent

    builder = StateGraph(AssistantState)
    builder.add_node("agent", agent)

    if store is not None:
        builder.add_node("recall", make_recall_node(store, user_id, recall_limit))
        builder.add_node("memorize", make_memorize_node(store, background_model, user_id))
        builder.add_edge(START, "recall")
        builder.add_edge("recall", "agent")
        if summary_interval > 0:
            builder.add_node(
                "summarize",
                make_summarize_node(store, background_model, user_id, summary_interval),
            )
            builder.add_edge("memorize", "summarize")
            builder.add_edge("summarize", END)
        else:
            builder.add_edge("memorize", END)
    else:
        builder.add_edge(START, "agent")

    if tools:
        builder.add_node("tools", ToolNode(tools))
        builder.add_edge("tools", "agent")
        builder.add_conditional_edges("agent", route, {"tools": "tools", after_agent: after_agent})
    else:
        builder.add_edge("agent", after_agent)

    return builder.compile(checkpointer=checkpointer)
