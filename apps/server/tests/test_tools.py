from datetime import datetime

from notario_server import tools as tools_module
from notario_server.settings import Settings
from notario_server.tools import build_tools, get_current_time


def test_get_current_time_is_iso():
    value = get_current_time.invoke({})
    # Parses without error => valid ISO 8601.
    datetime.fromisoformat(value)


def test_create_note_persists_via_repository(monkeypatch):
    captured = {}

    def fake_insert_note(database_url: str, content: str) -> int:
        captured["database_url"] = database_url
        captured["content"] = content
        return 42

    monkeypatch.setattr(tools_module, "insert_note", fake_insert_note)

    settings = Settings(database_url="postgresql://u:p@h:5432/db")
    create_note = next(t for t in build_tools(settings) if t.name == "create_note")

    result = create_note.invoke({"content": "buy milk"})

    assert captured["content"] == "buy milk"
    assert captured["database_url"] == "postgresql://u:p@h:5432/db"
    assert "42" in result
