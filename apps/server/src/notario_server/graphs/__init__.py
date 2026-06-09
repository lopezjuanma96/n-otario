"""Agent graphs.

M1 has a single conversational ("assistant") graph. A router and a meeting
"processor" graph arrive in M5; the router will pick a graph by session type.
"""

from .assistant import build_assistant_graph

__all__ = ["build_assistant_graph"]
