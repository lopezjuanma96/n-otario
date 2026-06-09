from __future__ import annotations

from langchain_core.language_models import BaseChatModel
from langchain_ollama import ChatOllama

from ..settings import Settings


def build_chat_model(settings: Settings) -> BaseChatModel:
    """Build the chat model for the agent (local Ollama for now)."""
    return ChatOllama(
        model=settings.llm_model,
        base_url=settings.ollama_base_url,
        temperature=0.3,
    )
