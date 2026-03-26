from __future__ import annotations

from pydantic import BaseModel

from apps.server.models.enums import MemoryCategory


class SyncPushItem(BaseModel):
    key: str
    content: str
    category: MemoryCategory = MemoryCategory.GENERAL
    version: int = 1


class SyncPushRequest(BaseModel):
    project_id: str
    items: list[SyncPushItem]


class SyncPullRequest(BaseModel):
    project_id: str
    keys: list[str] | None = None


class SyncResolveRequest(BaseModel):
    project_id: str
    key: str
    content: str
    version: int


class SyncResultItem(BaseModel):
    key: str
    status: str
    version: int | None = None
    server_version: int | None = None


class SyncPushResponse(BaseModel):
    results: list[SyncResultItem]


class SyncPullItem(BaseModel):
    key: str
    content: str
    category: str
    version: int
    updated_at: str | None


class SyncPullResponse(BaseModel):
    items: list[SyncPullItem]


class SyncResolveResponse(BaseModel):
    key: str
    version: int
    status: str


class SyncStatusItem(BaseModel):
    key: str
    version: int
    updated_at: str | None


class SyncStatusResponse(BaseModel):
    items: list[SyncStatusItem]
