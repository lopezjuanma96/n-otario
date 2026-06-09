from collections.abc import Iterator

from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
from langchain_core.messages import AIMessage
from langgraph.checkpoint.memory import InMemorySaver
from starlette.testclient import TestClient

from notario_server.app import app
from notario_server.graphs import build_assistant_graph


def _replies() -> Iterator[AIMessage]:
    while True:
        yield AIMessage(content="hello there friend")


def _fake_graph():
    model = GenericFakeChatModel(messages=_replies())
    return build_assistant_graph(
        model, tools=[], system_prompt="test", checkpointer=InMemorySaver()
    )


def test_health():
    with TestClient(app) as client:
        assert client.get("/health").json() == {"status": "ok"}


def test_ws_session_and_streamed_reply():
    with TestClient(app) as client:
        # Inject a deterministic graph after startup (no model/db needed).
        client.app.state.graph = _fake_graph()

        with client.websocket_connect("/ws") as ws:
            ws.send_json({"type": "session.start"})
            ready = ws.receive_json()
            assert ready["type"] == "session.ready"
            assert ready["session_id"]

            ws.send_json({"type": "user.message", "text": "hi"})

            parts = []
            while True:
                msg = ws.receive_json()
                if msg["type"] == "assistant.delta":
                    parts.append(msg["text"])
                elif msg["type"] == "assistant.done":
                    break
                else:  # pragma: no cover - unexpected
                    raise AssertionError(f"unexpected message: {msg}")

            received = " ".join("".join(parts).split())
            assert received == "hello there friend"
