"""Model provider abstraction.

Today this returns a local Ollama chat model. Because the graph only depends on
the LangChain ``BaseChatModel`` interface, swapping in an API provider later is a
change confined to this package.
"""

from .provider import build_chat_model

__all__ = ["build_chat_model"]
