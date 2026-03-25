"""ChromaDB client management."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ..utils.logger import get_logger

logger = get_logger(__name__)

_client_cache: dict[str, Any] = {}


def get_chroma_client(chroma_path: str):
    """Return a persistent ChromaDB client, cached per path."""
    if chroma_path in _client_cache:
        return _client_cache[chroma_path]

    try:
        import chromadb  # type: ignore[import-untyped]
    except ImportError:
        raise ImportError(
            "chromadb is required. Install with: pip install chromadb"
        )

    Path(chroma_path).mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=chroma_path)
    _client_cache[chroma_path] = client
    logger.info("chroma_client_created", path=chroma_path)
    return client


def get_chroma_collection(chroma_path: str, collection_name: str):
    """Get or create a ChromaDB collection by name."""
    client = get_chroma_client(chroma_path)
    return client.get_or_create_collection(
        name=collection_name,
        metadata={"hnsw:space": "cosine"},
    )
