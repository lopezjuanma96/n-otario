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
from .memory import open_checkpointer
from .models import build_chat_model
from .settings import get_settings
from .tools import build_tools
from .ws import handle_connection


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    logger.info("starting n-otario server (checkpointer={})", settings.checkpointer)
    model = build_chat_model(settings)
    tools = build_tools(settings)
    async with open_checkpointer(settings) as checkpointer:
        app.state.graph = build_assistant_graph(
            model,
            tools,
            system_prompt=settings.system_prompt,
            checkpointer=checkpointer,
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
