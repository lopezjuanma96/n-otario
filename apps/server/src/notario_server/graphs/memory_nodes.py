"""Long-term memory nodes for the assistant graph (M2).

Two nodes bracket the agent:

- ``recall`` (before the agent) semantic-searches the user's long-term memory
  store for the current message and exposes the hits via ``state["recalled"]``,
  which the agent node folds into its system prompt.
- ``memorize`` (after the agent) asks the model to extract durable facts about
  the user from the latest turn and writes each one to the store.

Both nodes close over the store, so the graph needs no ``store=`` compile-time
injection and the nodes stay trivially unit-testable.
"""

from __future__ import annotations

from collections.abc import Sequence
from uuid import uuid4

from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph import MessagesState
from langgraph.store.base import BaseStore

from ..memory.namespaces import MEMORY_NAMESPACE, SUMMARY_NAMESPACE

_EXTRACT_PROMPT = (
    "You maintain long-term memory for a personal assistant. From the user's "
    "message, extract durable facts worth remembering across future "
    "conversations: their name, stable preferences, ongoing projects, important "
    "people, and lasting constraints. Ignore questions, small talk, and anything "
    "about the assistant itself.\n\n"
    "Output each fact on its own line starting with '- ', phrased as a standalone "
    "statement about the user. If there is nothing worth remembering, output "
    "exactly: NONE"
)


_SUMMARY_PROMPT = (
    "Summarize the following conversation between a user and their assistant into a "
    "concise paragraph capturing the main topics, any decisions or outcomes, and any "
    "open threads. Write it so it is useful weeks later as a record of what this "
    "conversation was about. Do not invent anything that was not discussed."
)


def _message_text(message: BaseMessage) -> str:
    content = message.content
    return content if isinstance(content, str) else str(content)


def _last_user_text(messages: Sequence[BaseMessage]) -> str:
    """Content of the most recent human message, or '' if there is none."""
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            return _message_text(message)
    return ""


def _count_user_turns(messages: Sequence[BaseMessage]) -> int:
    return sum(1 for message in messages if isinstance(message, HumanMessage))


def _render_conversation(messages: Sequence[BaseMessage]) -> str:
    """Render the dialogue as plain 'User:/Assistant:' lines for summarization."""
    lines: list[str] = []
    for message in messages:
        if isinstance(message, HumanMessage):
            role = "User"
        elif isinstance(message, AIMessage):
            role = "Assistant"
        else:  # system / tool messages are not part of the dialogue
            continue
        text = _message_text(message).strip()
        if text:
            lines.append(f"{role}: {text}")
    return "\n".join(lines)


def _parse_facts(text: str) -> list[str]:
    """Pull ``- fact`` lines out of the extractor's reply; '' / NONE → no facts."""
    stripped = text.strip()
    if not stripped or stripped.upper().startswith("NONE"):
        return []
    facts: list[str] = []
    for raw in stripped.splitlines():
        line = raw.strip()
        if line.startswith("- "):
            fact = line[2:].strip()
            if fact:
                facts.append(fact)
    return facts


def make_recall_node(store: BaseStore, user_id: str, limit: int):
    """Build the pre-agent node that recalls memories relevant to the last message."""
    namespace = (MEMORY_NAMESPACE, user_id)

    async def recall(state: MessagesState) -> dict:
        query = _last_user_text(state["messages"])
        if not query:
            return {"recalled": ""}
        items = await store.asearch(namespace, query=query, limit=limit)
        recalled = "\n".join(f"- {item.value.get('text', '')}" for item in items)
        return {"recalled": recalled}

    return recall


def make_memorize_node(store: BaseStore, model: BaseChatModel, user_id: str):
    """Build the post-agent node that extracts and stores durable user facts."""
    namespace = (MEMORY_NAMESPACE, user_id)

    async def memorize(state: MessagesState) -> dict:
        user_text = _last_user_text(state["messages"])
        if not user_text:
            return {}
        response = await model.ainvoke(
            [SystemMessage(content=_EXTRACT_PROMPT), HumanMessage(content=user_text)]
        )
        content = response.content if isinstance(response.content, str) else str(response.content)
        for fact in _parse_facts(content):
            await store.aput(namespace, str(uuid4()), {"text": fact})
        return {}

    return memorize


def make_summarize_node(store: BaseStore, model: BaseChatModel, user_id: str, interval: int):
    """Build the post-agent node that summarizes the conversation every ``interval``
    user turns and upserts one summary per conversation (keyed by ``thread_id``).

    Stored under a separate ``summaries`` namespace — the episodic search tool (M2.4)
    reads it. On off-interval turns the node is a no-op (no model call).
    """
    namespace = (SUMMARY_NAMESPACE, user_id)

    async def summarize(state: MessagesState, config: RunnableConfig) -> dict:
        messages = state["messages"]
        turns = _count_user_turns(messages)
        if turns == 0 or turns % interval != 0:
            return {}
        conversation = _render_conversation(messages)
        if not conversation:
            return {}
        response = await model.ainvoke(
            [SystemMessage(content=_SUMMARY_PROMPT), HumanMessage(content=conversation)]
        )
        summary = (
            response.content if isinstance(response.content, str) else str(response.content)
        ).strip()
        if not summary:
            return {}
        thread_id = str((config.get("configurable") or {}).get("thread_id", "unknown"))
        await store.aput(namespace, thread_id, {"text": summary, "session_id": thread_id})
        return {}

    return summarize
