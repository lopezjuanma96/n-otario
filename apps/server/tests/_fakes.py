"""Shared offline fakes for the store / memory tests.

A keyword bag-of-words "embedding": each dimension flags one vocabulary word, so
a text and a query that share a word land close in vector space. Deterministic
and needs no model server — enough to exercise the store's semantic search wiring.
"""

from __future__ import annotations

from langchain_core.embeddings import Embeddings

VOCAB = ["coffee", "dog", "python", "guitar"]
EMBED_DIMS = len(VOCAB)


class KeywordEmbeddings(Embeddings):
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)

    @staticmethod
    def _vec(text: str) -> list[float]:
        low = text.lower()
        vec = [1.0 if word in low else 0.0 for word in VOCAB]
        if not any(vec):  # avoid an all-zero vector (undefined cosine similarity)
            vec = [1e-6] * len(VOCAB)
        return vec
