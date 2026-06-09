from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver

from ..settings import Settings


@asynccontextmanager
async def open_checkpointer(settings: Settings) -> AsyncIterator[BaseCheckpointSaver]:
    """Yield a checkpointer for the app's lifetime.

    Postgres in normal operation; an in-memory saver for tests / quick local runs
    (``NOTARIO_CHECKPOINTER=memory``). The Postgres saver owns a connection pool,
    so it must stay open for the whole app lifespan — hence the context manager.
    """
    if settings.checkpointer == "memory":
        yield InMemorySaver()
        return

    # Imported lazily so the in-memory path has no hard psycopg dependency.
    from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver

    async with AsyncPostgresSaver.from_conn_string(settings.database_url) as saver:
        await saver.setup()
        yield saver
