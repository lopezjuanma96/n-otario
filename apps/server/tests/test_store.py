"""Foundation tests for the long-term memory store (M2).

Runs fully offline: the in-memory store backend plus a deterministic keyword
embedding, so no Postgres or model server is needed. The point is to prove the
wiring — namespacing, writes, and vector recall over the ``text`` field — not the
quality of any real embedding model.
"""

from __future__ import annotations

from _fakes import EMBED_DIMS, KeywordEmbeddings

from notario_server.memory import open_store
from notario_server.settings import Settings


def _settings() -> Settings:
    return Settings(store="memory", embed_dims=EMBED_DIMS)


async def test_write_and_semantic_recall() -> None:
    async with open_store(_settings(), KeywordEmbeddings()) as store:
        namespace = ("memories", "user-1")
        await store.aput(namespace, "m1", {"text": "the user loves coffee in the morning"})
        await store.aput(namespace, "m2", {"text": "the user has a dog named Rex"})

        hits = await store.asearch(namespace, query="which coffee drink do they enjoy", limit=1)

        assert [hit.key for hit in hits] == ["m1"]


async def test_namespaces_isolate_users() -> None:
    async with open_store(_settings(), KeywordEmbeddings()) as store:
        await store.aput(("memories", "user-1"), "m1", {"text": "loves coffee"})

        # A different user's namespace must not see user-1's memories.
        hits = await store.asearch(("memories", "user-2"), query="coffee")

        assert hits == []
