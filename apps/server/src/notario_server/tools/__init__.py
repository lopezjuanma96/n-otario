"""Local tool registry.

M1 ships two starter tools. MCP-backed tools (Notion, Calendar, Drive) join this
registry in M3 via langchain-mcp-adapters; the graph just consumes the returned
list, so adding tools never touches graph code.
"""

from __future__ import annotations

from datetime import datetime

from langchain_core.tools import BaseTool, tool

from ..db import insert_note
from ..settings import Settings


@tool
def get_current_time() -> str:
    """Return the current local date and time in ISO 8601 format."""
    return datetime.now().astimezone().isoformat()


def build_tools(settings: Settings) -> list[BaseTool]:
    """Build the local tool set, binding tools that need configuration/IO."""

    @tool
    def create_note(content: str) -> str:
        """Save a short note for the user. Use for things to remember or to-dos."""
        note_id = insert_note(settings.database_url, content)
        return f"Saved note #{note_id}."

    return [get_current_time, create_note]
