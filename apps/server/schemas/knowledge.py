from __future__ import annotations

from pydantic import BaseModel


class KnowledgeSearchRequest(BaseModel):
    query_embedding: list[float]
    project_id: str | None = None
    top_k: int = 5


class KnowledgeSearchItem(BaseModel):
    id: str
    memory_id: str
    chunk_index: int
    chunk_text: str
    metadata: EmbeddingMetadata | None
    project_id: str
    memory_key: str
    similarity: float


class EmbeddingMetadata(BaseModel):
    """Structured JSONB for knowledge_embedding.metadata"""
    class Config:
        extra = "allow"


class KnowledgeSearchResponse(BaseModel):
    items: list[KnowledgeSearchItem]
