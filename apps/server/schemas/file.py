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
    visibility: str | None = None
    owner_id: str | None = None


class FileTreeNode(BaseModel):
    type: str  # "directory" or "file"
    id: str
    name: str
    path: str
    parent_id: str | None = None
    size: int | None = None
    mime_type: str | None = None
    visibility: str | None = None
    owner_id: str | None = None
    shared_file_id: str | None = None   # 个人文件已共享标记
    shared_from_id: str | None = None   # 项目文件共享来源


class FileShareResponse(BaseModel):
    """共享到项目后返回的新文件信息"""
    id: str
    name: str
    path: str
    size: int
    mime_type: str | None
    visibility: str
    shared_from_id: str
