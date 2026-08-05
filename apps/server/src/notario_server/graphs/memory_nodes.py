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
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from langgraph.graph import MessagesState
from langgraph.store.base import BaseStore

MEMORY_NAMESPACE = "memories"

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


def _last_user_text(messages: Sequence[BaseMessage]) -> str:
    """Content of the most recent human message, or '' if there is none."""
    for message in reversed(messages):
        if isinstance(message, HumanMessage):
            content = message.content
            return content if isinstance(content, str) else str(content)
    return ""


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
