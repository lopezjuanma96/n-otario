"""Persistence wiring.

M1 wires the short-term (thread) checkpointer. The long-term semantic store and
episodic recall (M2) will live alongside it here.
"""

from .checkpointer import open_checkpointer

__all__ = ["open_checkpointer"]
