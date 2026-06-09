"""n-otario wire protocol.

A single discriminated-union JSON envelope shared by every client and the server.
This is the one hard boundary in the system: clients and server only ever exchange
these messages, which lets each component be built and tested in isolation.

New transports (audio, image) are added as *new message types* here; the control
channel shape does not change.
"""

from .envelope import (
    AssistantDelta,
    AssistantDone,
    ClientMessage,
    ErrorMessage,
    ServerMessage,
    SessionReady,
    SessionStart,
    UserMessage,
    parse_client,
    parse_server,
    to_json,
)

__all__ = [
    "SessionStart",
    "SessionReady",
    "UserMessage",
    "AssistantDelta",
    "AssistantDone",
    "ErrorMessage",
    "ClientMessage",
    "ServerMessage",
    "parse_client",
    "parse_server",
    "to_json",
]
