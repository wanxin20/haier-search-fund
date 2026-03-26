from __future__ import annotations

from pydantic import BaseModel


class EmbeddingMetadata(BaseModel):
    """Structured JSONB for knowledge_embedding.metadata"""
    class Config:
        extra = "allow"


# ── 搜索 ──────────────────────────────────────────────────────

class KnowledgeSearchRequest(BaseModel):
    """多模态搜索请求。

    至少提供 query(文本) 或 image(图片URL/Base64) 之一。
    两者同时提供时使用 fusion 模式合并为单一查询向量。
    """
    query: str | None = None
    image: str | None = None
    query_embedding: list[float] | None = None
    project_id: str | None = None
    content_types: list[str] | None = None
    top_k: int = 5


class KnowledgeSearchItem(BaseModel):
    id: str
    memory_id: str
    file_id: str | None = None
    chunk_index: int
    chunk_text: str
    content_type: str = "text"
    thumbnail_url: str | None = None
    source_name: str | None = None
    metadata: EmbeddingMetadata | None = None
    project_id: str
    memory_key: str
    similarity: float
    rrf_score: float | None = None


class KnowledgeSearchResponse(BaseModel):
    items: list[KnowledgeSearchItem]
    total: int = 0


# ── 索引管理 ──────────────────────────────────────────────────

class IndexFileRequest(BaseModel):
    project_id: str
    file_ids: list[str] | None = None


class IndexStatusItem(BaseModel):
    file_id: str
    file_name: str
    mime_type: str | None = None
    status: str
    content_type: str = "text"
    chunk_count: int = 0
    error_message: str | None = None
