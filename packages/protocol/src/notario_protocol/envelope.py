"""Message envelope definitions.

Every message carries a string ``type`` used as the Pydantic discriminator. Client
-> server and server -> client messages are kept as separate unions so each side
validates only what it can legitimately receive.
"""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import BaseModel, Field, TypeAdapter

# --- Client -> server ---------------------------------------------------------


class SessionStart(BaseModel):
    """Open or resume a session. Omit ``session_id`` to start a fresh one."""

    type: Literal["session.start"] = "session.start"
    session_id: str | None = None


class UserMessage(BaseModel):
    """A text turn from the user."""

    type: Literal["user.message"] = "user.message"
    text: str


# --- Server -> client ---------------------------------------------------------


class SessionReady(BaseModel):
    """Server acknowledges the (possibly newly created) session."""

    type: Literal["session.ready"] = "session.ready"
    session_id: str


class AssistantDelta(BaseModel):
    """A streamed chunk of the assistant's reply."""

    type: Literal["assistant.delta"] = "assistant.delta"
    text: str


class AssistantDone(BaseModel):
    """Marks the end of an assistant reply (flush downstream consumers)."""

    type: Literal["assistant.done"] = "assistant.done"


class ErrorMessage(BaseModel):
    """A recoverable error surfaced to the client."""

    type: Literal["error"] = "error"
    message: str


ClientMessage = Annotated[
    SessionStart | UserMessage,
    Field(discriminator="type"),
]
ServerMessage = Annotated[
    SessionReady | AssistantDelta | AssistantDone | ErrorMessage,
    Field(discriminator="type"),
]

_client_adapter: TypeAdapter[ClientMessage] = TypeAdapter(ClientMessage)
_server_adapter: TypeAdapter[ServerMessage] = TypeAdapter(ServerMessage)


def parse_client(raw: str | bytes) -> ClientMessage:
    """Validate and parse a client -> server message from JSON."""
    return _client_adapter.validate_json(raw)


def parse_server(raw: str | bytes) -> ServerMessage:
    """Validate and parse a server -> client message from JSON."""
    return _server_adapter.validate_json(raw)


def to_json(message: BaseModel) -> str:
    """Serialize any envelope message to a JSON string for the wire."""
    return message.model_dump_json()
