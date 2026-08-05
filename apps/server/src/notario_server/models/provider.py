from __future__ import annotations

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from langchain_ollama import ChatOllama, OllamaEmbeddings

from ..settings import Settings


def build_chat_model(settings: Settings) -> BaseChatModel:
    """Build the chat model for the agent (local Ollama for now)."""
    return ChatOllama(
        model=settings.llm_model,
        base_url=settings.ollama_base_url,
        temperature=0.3,
    )


def build_utility_model(settings: Settings) -> BaseChatModel:
    """Build the small, fast model for background text tasks (fact extraction,
    summarization).

    These jobs read text and emit text — no tool-calling — so a lightweight model
    fits. Runs at low temperature for stable, deterministic output. Defaults to
    gemma3:1b; set ``NOTARIO_UTILITY_MODEL`` to the chat model to fall back.
    """
    return ChatOllama(
        model=settings.utility_model,
        base_url=settings.ollama_base_url,
        temperature=0.0,
    )


def build_embeddings(settings: Settings) -> Embeddings:
    """Build the embeddings model for long-term memory (local Ollama for now).

    Same swappable-provider philosophy as ``build_chat_model``: the store only
    depends on the LangChain ``Embeddings`` interface, so swapping in an API
    provider later is confined to this package.
    """
    return OllamaEmbeddings(
        model=settings.embed_model,
        base_url=settings.ollama_base_url,
    )
