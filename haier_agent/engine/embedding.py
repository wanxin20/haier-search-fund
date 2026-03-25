"""Embedding abstraction layer — supports Voyage AI and local BGE models."""

from __future__ import annotations

import abc
from typing import Sequence

from ..utils.logger import get_logger

logger = get_logger(__name__)


class EmbeddingProvider(abc.ABC):
    """Abstract base class for embedding providers."""

    @abc.abstractmethod
    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """Return one embedding vector per input text."""
        ...

    @abc.abstractmethod
    def dimension(self) -> int:
        """Return the dimensionality of the embedding vectors."""
        ...


class VoyageEmbedding(EmbeddingProvider):
    """Voyage AI embedding provider (requires ``voyageai`` package)."""

    def __init__(self, api_key: str, model: str = "voyage-3"):
        self.model = model
        try:
            import voyageai  # type: ignore[import-untyped]
            self._client = voyageai.Client(api_key=api_key)
        except ImportError:
            raise ImportError(
                "voyageai package is required for VoyageEmbedding. "
                "Install with: pip install voyageai"
            )

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        result = self._client.embed(list(texts), model=self.model)
        return result.embeddings  # type: ignore[return-value]

    def dimension(self) -> int:
        return 1024  # voyage-3 default


class LocalBGEEmbedding(EmbeddingProvider):
    """Local BGE embedding via sentence-transformers (CPU friendly)."""

    def __init__(self, model_name: str = "BAAI/bge-small-zh-v1.5"):
        self.model_name = model_name
        self._model = None
        self._dim: int | None = None

    def _load(self):
        if self._model is not None:
            return
        try:
            from sentence_transformers import SentenceTransformer  # type: ignore
            self._model = SentenceTransformer(self.model_name)
            # Probe dimension
            probe = self._model.encode(["hello"])
            self._dim = len(probe[0])
            logger.info("bge_model_loaded", model=self.model_name, dim=self._dim)
        except ImportError:
            raise ImportError(
                "sentence-transformers is required for LocalBGEEmbedding. "
                "Install with: pip install sentence-transformers"
            )

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        self._load()
        assert self._model is not None
        vectors = self._model.encode(list(texts), normalize_embeddings=True)
        return [v.tolist() for v in vectors]

    def dimension(self) -> int:
        self._load()
        return self._dim or 512


def get_embedding_provider(
    voyage_api_key: str = "",
) -> EmbeddingProvider:
    """Factory — prefer Voyage if an API key is provided, else fall back to local BGE."""
    if voyage_api_key:
        return VoyageEmbedding(api_key=voyage_api_key)
    return LocalBGEEmbedding()
