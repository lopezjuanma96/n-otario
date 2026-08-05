"""Server configuration, loaded from environment (prefix ``NOTARIO_``) or .env."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SYSTEM_PROMPT = (
    "You are n-otario, a concise and practical personal assistant. "
    "Help the user capture notes, ideas, and tasks. When a tool is relevant "
    "(e.g. saving a note or checking the time), use it. Keep replies short and "
    "to the point."
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="NOTARIO_", env_file=".env", extra="ignore")

    database_url: str = "postgresql://notario:notario@localhost:5432/notario"
    ollama_base_url: str = "http://localhost:11434"
    llm_model: str = "qwen2.5:7b-instruct"
    # Small, fast model for background text tasks (fact extraction, summarization).
    # No tool-calling needed; defaults to the chat model until a smaller one is
    # validated (e.g. gemma3:1b).
    utility_model: str = "qwen2.5:7b-instruct"
    embed_model: str = "nomic-embed-text"
    embed_dims: int = 768  # nomic-embed-text output size; must match embed_model.

    # Single-user personal assistant for now; namespaces this user's memories.
    user_id: str = "default"
    recall_limit: int = 5  # max long-term memories injected into the prompt per turn.
    summary_interval: int = 4  # summarize the conversation every N user turns; 0 disables.

    # "postgres" persists threads/memory; "memory" is ephemeral (tests, quick runs).
    checkpointer: Literal["postgres", "memory"] = "postgres"
    # Long-term memory store; same postgres/memory split as the checkpointer.
    store: Literal["postgres", "memory"] = "postgres"

    host: str = "0.0.0.0"
    port: int = 8000

    system_prompt: str = DEFAULT_SYSTEM_PROMPT


@lru_cache
def get_settings() -> Settings:
    return Settings()
