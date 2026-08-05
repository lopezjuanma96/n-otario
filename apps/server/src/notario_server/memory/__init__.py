"""Persistence wiring.

Two backends live side by side here: the short-term (thread) checkpointer that
holds a conversation's message history, and the long-term semantic ``store`` that
holds cross-conversation memories with vector recall (M2).
"""

from .checkpointer import open_checkpointer
from .store import open_store

__all__ = ["open_checkpointer", "open_store"]
