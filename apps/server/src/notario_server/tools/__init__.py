"""Local tool registry.

Starter tools plus the M2 episodic ``search_past_conversations``. MCP-backed tools
(Notion, Calendar, Drive) join this registry in M3 via langchain-mcp-adapters; the
graph just consumes the returned list, so adding tools never touches graph code.
"""

from __future__ import annotations

from datetime import datetime

from langchain_core.tools import BaseTool, tool
from langgraph.store.base import BaseStore

from ..db import insert_note
from ..memory.namespaces import SUMMARY_NAMESPACE
from ..settings import Settings

# How many past-conversation summaries the episodic search returns at most.
_SEARCH_LIMIT = 3


@tool
def get_current_time() -> str:
    """Return the current local date and time in ISO 8601 format."""
    return datetime.now().astimezone().isoformat()


def build_tools(settings: Settings, store: BaseStore | None = None) -> list[BaseTool]:
    """Build the local tool set, binding tools that need configuration/IO.

    The episodic ``search_past_conversations`` tool is added only when a long-term
    memory ``store`` is available (it reads the summaries the summarizer writes).
    """

    @tool
    def create_note(content: str) -> str:
        """Save a short note for the user. Use for things to remember or to-dos."""
        note_id = insert_note(settings.database_url, content)
        return f"Saved note #{note_id}."

    tools: list[BaseTool] = [get_current_time, create_note]

    if store is not None:
        namespace = (SUMMARY_NAMESPACE, settings.user_id)

        @tool
        async def search_past_conversations(query: str) -> str:
            """Search summaries of the user's past conversations and return the most
            relevant ones. Use this when the user refers to something discussed in an
            earlier conversation, or asks what you talked about before."""
            items = await store.asearch(namespace, query=query, limit=_SEARCH_LIMIT)
            summaries = [str(item.value.get("text", "")).strip() for item in items]
            summaries = [s for s in summaries if s]
            if not summaries:
                return "No relevant past conversations found."
            return "\n\n".join(f"{i}. {s}" for i, s in enumerate(summaries, 1))

        tools.append(search_past_conversations)

    return tools
