from __future__ import annotations

from pydantic import BaseModel

from apps.server.models.enums import MemoryCategory


class MemoryMetadata(BaseModel):
    """Structured JSONB for memory.metadata"""
    source: str | None = None
    tags: list[str] | None = None


class MemoryResponse(BaseModel):
    id: str
    project_id: str
    user_id: str
    category: str
    key: str
    content: str
    version: int
    updated_at: str | None


class MemorySyncRequest(BaseModel):
    project_id: str
    key: str
    content: str
    category: MemoryCategory = MemoryCategory.GENERAL
    metadata: MemoryMetadata | None = None


class MemoryPullRequest(BaseModel):
    project_id: str
    key: str


class MemoryListResponse(BaseModel):
    items: list[MemoryResponse]
    total: int
