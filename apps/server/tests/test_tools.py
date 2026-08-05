from datetime import datetime

from _fakes import EMBED_DIMS, KeywordEmbeddings

from notario_server import tools as tools_module
from notario_server.memory import open_store
from notario_server.memory.namespaces import SUMMARY_NAMESPACE
from notario_server.settings import Settings
from notario_server.tools import build_tools, get_current_time


def _store_settings() -> Settings:
    return Settings(store="memory", embed_dims=EMBED_DIMS)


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


def test_search_tool_absent_without_a_store():
    names = {t.name for t in build_tools(Settings())}
    assert "search_past_conversations" not in names


async def test_search_past_conversations_ranks_relevant_summary_first():
    async with open_store(_store_settings(), KeywordEmbeddings()) as store:
        ns = (SUMMARY_NAMESPACE, "default")
        await store.aput(ns, "s1", {"text": "we planned a coffee tasting trip", "session_id": "s1"})
        await store.aput(ns, "s2", {"text": "we debugged a python script", "session_id": "s2"})

        search = next(
            t
            for t in build_tools(_store_settings(), store=store)
            if t.name == "search_past_conversations"
        )
        result = await search.ainvoke({"query": "what did we say about coffee?"})

        # Both may be returned by top-k, but the coffee summary must rank first.
        assert "coffee" in result.split("\n\n")[0]


async def test_search_past_conversations_reports_no_results():
    async with open_store(_store_settings(), KeywordEmbeddings()) as store:
        search = next(
            t
            for t in build_tools(_store_settings(), store=store)
            if t.name == "search_past_conversations"
        )

        result = await search.ainvoke({"query": "anything"})

        assert result == "No relevant past conversations found."
