"""Local vector cache backed by ChromaDB for semantic memory search."""

from __future__ import annotations

import hashlib
import uuid
from typing import Any

from ..db.chroma import get_chroma_collection
from ..engine.embedding import get_embedding_provider
from ..config import get_settings
from ..utils.logger import get_logger

logger = get_logger(__name__)


class LocalVectorStore:
    """Thin wrapper around a ChromaDB collection for memory vectors."""

    def __init__(self, chroma_path: str, collection_name: str = "memory_vectors"):
        self.chroma_path = chroma_path
        self.collection_name = collection_name
        self._collection = None
        self._embedder = None

    def _init(self):
        if self._collection is None:
            self._collection = get_chroma_collection(
                self.chroma_path, self.collection_name
            )
            settings = get_settings()
            self._embedder = get_embedding_provider(settings.voyage_api_key)

    def add(self, text: str, metadata: dict[str, Any] | None = None) -> str:
        """Embed and store a text snippet. Returns the assigned ID."""
        self._init()
        assert self._embedder is not None
        assert self._collection is not None

        doc_id = hashlib.sha256(text.encode()).hexdigest()[:16]
        embedding = self._embedder.embed([text])[0]

        self._collection.upsert(
            ids=[doc_id],
            embeddings=[embedding],
            documents=[text],
            metadatas=[metadata or {}],
        )
        return doc_id

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """Semantic search over stored memory vectors."""
        self._init()
        assert self._embedder is not None
        assert self._collection is not None

        try:
            q_vec = self._embedder.embed([query])[0]
            results = self._collection.query(
                query_embeddings=[q_vec],
                n_results=top_k,
            )
        except Exception as exc:
            logger.error("vector_search_failed", error=str(exc))
            return []

        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
        dists = results.get("distances", [[]])[0]

        return [
            {"text": d, "metadata": m, "score": round(1.0 - dist, 4)}
            for d, m, dist in zip(docs, metas, dists)
        ]

    def delete(self, doc_id: str) -> None:
        self._init()
        assert self._collection is not None
        self._collection.delete(ids=[doc_id])
