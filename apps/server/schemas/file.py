from __future__ import annotations

from pydantic import BaseModel


class DirectoryCreate(BaseModel):
    project_id: str
    name: str
    parent_id: str | None = None


class DirectoryResponse(BaseModel):
    id: str
    name: str
    path: str


class FileUploadResponse(BaseModel):
    id: str
    name: str
    path: str
    size: int
    mime_type: str | None


class FileTreeNode(BaseModel):
    type: str  # "directory" or "file"
    id: str
    name: str
    path: str
    parent_id: str | None = None
    size: int | None = None
    mime_type: str | None = None
