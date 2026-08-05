"""WebSocket session handling: translate envelopes <-> graph runs.

Each WebSocket connection drives one or more sessions. A session maps directly to
a LangGraph ``thread_id``, so resuming a session id transparently restores history
from the checkpointer.
"""

from __future__ import annotations

from uuid import uuid4

from langchain_core.messages import AIMessageChunk, HumanMessage
from langchain_core.runnables import RunnableConfig
from langgraph.graph.state import CompiledStateGraph
from loguru import logger
from starlette.websockets import WebSocket, WebSocketDisconnect

from notario_protocol import (
    AssistantDelta,
    AssistantDone,
    ErrorMessage,
    SessionReady,
    SessionStart,
    UserMessage,
    parse_client,
    to_json,
)


async def _stream_reply(
    websocket: WebSocket, graph: CompiledStateGraph, session_id: str, text: str
) -> None:
    """Run the graph for one user turn, streaming assistant tokens to the client."""
    config: RunnableConfig = {"configurable": {"thread_id": session_id}}
    async for chunk, meta in graph.astream(
        {"messages": [HumanMessage(content=text)]},
        config,
        stream_mode="messages",
    ):
        # Only the agent node's tokens are the reply; the memorize node also calls
        # the model (fact extraction) and must not leak to the client.
        if (
            isinstance(meta, dict)
            and meta.get("langgraph_node") == "agent"
            and isinstance(chunk, AIMessageChunk)
            and isinstance(chunk.content, str)
            and chunk.content
        ):
            await websocket.send_text(to_json(AssistantDelta(text=chunk.content)))
    await websocket.send_text(to_json(AssistantDone()))


async def handle_connection(websocket: WebSocket, graph: CompiledStateGraph) -> None:
    """Main receive loop for a single WebSocket connection."""
    await websocket.accept()
    session_id: str | None = None
    try:
        while True:
            message = parse_client(await websocket.receive_text())

            if isinstance(message, SessionStart):
                session_id = message.session_id or uuid4().hex
                await websocket.send_text(to_json(SessionReady(session_id=session_id)))

            elif isinstance(message, UserMessage):
                if session_id is None:
                    # Tolerate a message before an explicit session.start.
                    session_id = uuid4().hex
                    await websocket.send_text(to_json(SessionReady(session_id=session_id)))
                try:
                    await _stream_reply(websocket, graph, session_id, message.text)
                except Exception as exc:  # noqa: BLE001 - surface to client, keep socket alive
                    logger.exception("error while generating reply")
                    await websocket.send_text(to_json(ErrorMessage(message=str(exc))))

    except WebSocketDisconnect:
        logger.info("client disconnected (session={})", session_id)
