"""Foundation tests for the long-term memory store (M2).

Runs fully offline: the in-memory store backend plus a deterministic keyword
embedding, so no Postgres or model server is needed. The point is to prove the
wiring — namespacing, writes, and vector recall over the ``text`` field — not the
quality of any real embedding model.
"""

from __future__ import annotations

from langchain_core.embeddings import Embeddings

from notario_server.memory import open_store
from notario_server.settings import Settings

# A tiny bag-of-words "embedding": each dimension flags one keyword. Semantically
# similar text/query pairs (sharing a keyword) land close in vector space.
_VOCAB = ["coffee", "dog", "python", "guitar"]


class _KeywordEmbeddings(Embeddings):
    """Deterministic keyword embedding — no model server needed."""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        vecs: list[list[float]] = []
        for text in texts:
            low = text.lower()
            vec = [1.0 if word in low else 0.0 for word in _VOCAB]
            if not any(vec):  # avoid an all-zero vector (undefined cosine similarity)
                vec = [1e-6] * len(_VOCAB)
            vecs.append(vec)
        return vecs

    def embed_query(self, text: str) -> list[float]:
        return self.embed_documents([text])[0]


def _settings() -> Settings:
    return Settings(store="memory", embed_dims=len(_VOCAB))


async def test_write_and_semantic_recall() -> None:
    async with open_store(_settings(), _KeywordEmbeddings()) as store:
        namespace = ("memories", "user-1")
        await store.aput(namespace, "m1", {"text": "the user loves coffee in the morning"})
        await store.aput(namespace, "m2", {"text": "the user has a dog named Rex"})

        hits = await store.asearch(namespace, query="which coffee drink do they enjoy", limit=1)

        assert [hit.key for hit in hits] == ["m1"]


async def test_namespaces_isolate_users() -> None:
    async with open_store(_settings(), _KeywordEmbeddings()) as store:
        await store.aput(("memories", "user-1"), "m1", {"text": "loves coffee"})

        # A different user's namespace must not see user-1's memories.
        hits = await store.asearch(("memories", "user-2"), query="coffee")

        assert hits == []
