from __future__ import annotations

from pydantic import BaseModel


class WorkspaceResponse(BaseModel):
    id: str
    name: str
    description: str | None
    owner_id: str
    created_at: str | None
    updated_at: str | None


class WorkspaceCreate(BaseModel):
    name: str
    description: str | None = None


class WorkspaceUpdate(BaseModel):
    name: str | None = None
    description: str | None = None


class WorkspaceListResponse(BaseModel):
    items: list[WorkspaceResponse]
    total: int
