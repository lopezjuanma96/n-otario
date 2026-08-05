"""Model provider abstraction.

Today this returns local Ollama models (chat + embeddings). Because callers only
depend on the LangChain ``BaseChatModel`` / ``Embeddings`` interfaces, swapping in
an API provider later is a change confined to this package.
"""

from .provider import build_chat_model, build_embeddings, build_utility_model

__all__ = ["build_chat_model", "build_embeddings", "build_utility_model"]
