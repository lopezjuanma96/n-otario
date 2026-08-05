"""FastAPI application: health check + the /ws session endpoint.

The agent graph is built once at startup (with whatever checkpointer the settings
select) and stored on ``app.state.graph``. Tests can swap ``app.state.graph`` after
startup to inject a fake model.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket
from loguru import logger

from .graphs import build_assistant_graph
from .memory import open_checkpointer, open_store
from .models import build_chat_model, build_embeddings, build_utility_model
from .settings import get_settings
from .tools import build_tools
from .ws import handle_connection


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logger.info(
        "starting n-otario server (checkpointer={}, store={})",
        settings.checkpointer,
        settings.store,
    )
    model = build_chat_model(settings)
    utility_model = build_utility_model(settings)
    embeddings = build_embeddings(settings)
    async with (
        open_checkpointer(settings) as checkpointer,
        open_store(settings, embeddings) as store,
    ):
        # Built here so the episodic search tool can bind the now-open store.
        tools = build_tools(settings, store=store)
        app.state.store = store
        app.state.graph = build_assistant_graph(
            model,
            tools,
            system_prompt=settings.system_prompt,
            checkpointer=checkpointer,
            store=store,
            utility_model=utility_model,
            user_id=settings.user_id,
            recall_limit=settings.recall_limit,
            summary_interval=settings.summary_interval,
        )
        yield
    logger.info("n-otario server stopped")


app = FastAPI(title="n-otario", lifespan=lifespan)


@app.get("/health")
async def health() -> dict:
    return {"status": "ok"}


@app.websocket("/ws")
async def ws_endpoint(websocket: WebSocket) -> None:
    await handle_connection(websocket, websocket.app.state.graph)
