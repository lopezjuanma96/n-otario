from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from langchain_core.embeddings import Embeddings
from langgraph.store.base import BaseStore, IndexConfig

from ..settings import Settings


@asynccontextmanager
async def open_store(
    settings: Settings,
    embeddings: Embeddings,
) -> AsyncIterator[BaseStore]:
    """Yield the long-term memory store for the app's lifetime.

    Mirrors ``open_checkpointer``: a pgvector-backed ``AsyncPostgresStore`` in
    normal operation, an ``InMemoryStore`` for tests / quick local runs
    (``NOTARIO_STORE=memory``). Both carry a vector index so
    ``store.asearch(namespace, query=...)`` does semantic recall over each item's
    ``text`` field. The Postgres store owns a connection pool, so it must stay open
    for the whole app lifespan — hence the context manager.
    """
    index: IndexConfig = {
        "dims": settings.embed_dims,
        "embed": embeddings,
        "fields": ["text"],
    }

    if settings.store == "memory":
        from langgraph.store.memory import InMemoryStore

        yield InMemoryStore(index=index)
        return

    # Imported lazily so the in-memory path has no hard psycopg dependency.
    from typing import cast

    from langgraph.store.postgres.aio import AsyncPostgresStore
    from langgraph.store.postgres.base import PostgresIndexConfig

    # PostgresIndexConfig adds ann_index_config/distance_type on top of IndexConfig;
    # both are optional at runtime (the store fills sensible defaults), so the shared
    # index dict is a valid subset.
    async with AsyncPostgresStore.from_conn_string(
        settings.database_url, index=cast(PostgresIndexConfig, index)
    ) as store:
        await store.setup()
        yield store
