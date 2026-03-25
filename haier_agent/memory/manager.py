"""MemoryManager — unified interface for long-term and vector memory."""

from __future__ import annotations

from typing import Any

from ..config import AppSettings
from .long_term import LongTermMemory
from .vector_store import LocalVectorStore
from ..utils.logger import get_logger

logger = get_logger(__name__)


class MemoryManager:
    """Facade over long-term and vector memory stores.

    Short-term conversation memory is now managed by Claude Agent SDK's
    automatic context compaction — no manual token windowing needed.
    """

    def __init__(self, settings: AppSettings):
        self.settings = settings
        self.long = LongTermMemory(settings.db_path)
        self.vector = LocalVectorStore(settings.chroma_path)

    # ------------------------------------------------------------------
    # Long-term (entity-fact pairs)
    # ------------------------------------------------------------------

    def list_long_term(
        self, category: str | None = None
    ) -> list[tuple[str, str, str]]:
        """Return (key, value, category) tuples."""
        return self.long.list_all(category)

    def set_long_term(self, key: str, value: str, category: str = "general") -> None:
        self.long.upsert(key, value, category)

    def delete_long_term(self, key: str) -> bool:
        return self.long.delete(key)

    # ------------------------------------------------------------------
    # Vector (semantic cache)
    # ------------------------------------------------------------------

    def search_similar(self, text: str, top_k: int = 5) -> list[dict[str, Any]]:
        return self.vector.search(text, top_k=top_k)

    def store_vector(self, text: str, metadata: dict[str, Any] | None = None) -> None:
        self.vector.add(text, metadata)
