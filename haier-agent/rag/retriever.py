"""Semantic retrieval over the ChromaDB knowledge base."""

from __future__ import annotations

from typing import Any

from ..config import AppSettings
from ..db.chroma import get_chroma_collection
from ..engine.embedding import get_embedding_provider
from ..utils.logger import get_logger

logger = get_logger(__name__)


class Retriever:
    """Query the local ChromaDB collection for semantically similar chunks."""

    def __init__(self, settings: AppSettings):
        self.settings = settings
        self._collection = None
        self._embedder = None

    def _init(self):
        if self._collection is None:
            self._collection = get_chroma_collection(
                self.settings.chroma_path, "knowledge_base"
            )
            self._embedder = get_embedding_provider(self.settings.voyage_api_key)

    def search(
        self,
        query: str,
        top_k: int = 5,
        where: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Return the top-k most relevant chunks for *query*.

        Each result dict has keys: ``text``, ``source``, ``score``, ``metadata``.
        """
        self._init()
        assert self._embedder is not None
        assert self._collection is not None

        try:
            query_embedding = self._embedder.embed([query])[0]
        except Exception as exc:
            logger.error("embedding_failed", error=str(exc))
            return []

        try:
            query_kwargs: dict[str, Any] = {
                "query_embeddings": [query_embedding],
                "n_results": top_k,
            }
            if where:
                query_kwargs["where"] = where

            results = self._collection.query(**query_kwargs)
        except Exception as exc:
            logger.error("chroma_query_failed", error=str(exc))
            return []

        # Unpack ChromaDB results
        docs = results.get("documents", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]

        hits: list[dict[str, Any]] = []
        for doc, meta, dist in zip(docs, metadatas, distances):
            hits.append(
                {
                    "text": doc,
                    "source": meta.get("source", "unknown"),
                    "score": round(1.0 - dist, 4),  # cosine similarity
                    "metadata": meta,
                }
            )
        return hits
