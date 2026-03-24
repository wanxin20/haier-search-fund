"""File -> Chunk -> Embed -> ChromaDB indexer."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from ..config import AppSettings
from ..db.chroma import get_chroma_collection
from ..engine.embedding import get_embedding_provider
from .chunker import chunk_text
from .parsers import parse_file
from ..utils.logger import get_logger

logger = get_logger(__name__)


class Indexer:
    """Index local files into ChromaDB for semantic retrieval."""

    def __init__(self, settings: AppSettings):
        self.settings = settings
        self.collection = get_chroma_collection(
            settings.chroma_path, "knowledge_base"
        )
        self.embedder = get_embedding_provider(settings.voyage_api_key)

    def index_file(self, file_path: str, metadata: dict[str, Any] | None = None) -> int:
        """Parse, chunk, embed and store a single file.

        Returns the number of chunks indexed.
        """
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError(f"文件不存在: {file_path}")

        text = parse_file(str(path))
        if not text.strip():
            logger.warning("indexer_empty_file", path=file_path)
            return 0

        chunks = chunk_text(
            text,
            chunk_size=self.settings.chunk_size,
            chunk_overlap=self.settings.chunk_overlap,
        )

        if not chunks:
            return 0

        # Generate stable IDs based on file path + chunk index
        ids = [
            hashlib.sha256(f"{file_path}::{i}".encode()).hexdigest()[:16]
            for i in range(len(chunks))
        ]

        embeddings = self.embedder.embed(chunks)

        meta = metadata or {}
        metadatas = [
            {**meta, "source": str(path.name), "chunk_index": i}
            for i in range(len(chunks))
        ]

        self.collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=chunks,
            metadatas=metadatas,
        )

        logger.info("file_indexed", path=file_path, chunks=len(chunks))
        return len(chunks)

    def index_directory(self, dir_path: str) -> int:
        """Recursively index all supported files under *dir_path*."""
        root = Path(dir_path)
        total = 0
        supported = {".pdf", ".docx", ".xlsx", ".pptx", ".txt", ".md", ".csv"}
        for fpath in root.rglob("*"):
            if fpath.suffix.lower() in supported and fpath.is_file():
                try:
                    total += self.index_file(str(fpath))
                except Exception as exc:
                    logger.error("index_file_error", path=str(fpath), error=str(exc))
        return total

    def delete_file(self, file_path: str) -> None:
        """Remove all chunks for a given file from the index."""
        # ChromaDB where filter on source metadata
        self.collection.delete(where={"source": Path(file_path).name})
        logger.info("file_removed_from_index", path=file_path)
