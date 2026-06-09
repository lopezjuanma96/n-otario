import pytest
from pydantic import ValidationError

from notario_protocol import (
    AssistantDelta,
    SessionStart,
    UserMessage,
    parse_client,
    parse_server,
    to_json,
)


def test_client_roundtrip():
    msg = UserMessage(text="hello")
    parsed = parse_client(to_json(msg))
    assert isinstance(parsed, UserMessage)
    assert parsed.text == "hello"


def test_session_start_optional_id():
    parsed = parse_client(to_json(SessionStart()))
    assert isinstance(parsed, SessionStart)
    assert parsed.session_id is None


def test_server_roundtrip():
    parsed = parse_server(to_json(AssistantDelta(text="hi")))
    assert isinstance(parsed, AssistantDelta)
    assert parsed.text == "hi"


def test_discriminator_rejects_wrong_direction():
    # AssistantDelta is a server message; it must not parse as a client message.
    with pytest.raises(ValidationError):
        parse_client(to_json(AssistantDelta(text="nope")))
