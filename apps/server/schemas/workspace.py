from __future__ import annotations

from pydantic import BaseModel


class WorkspaceResponse(BaseModel):
    id: str
    name: str
    description: str | None
    owner_id: str
    member_count: int | None = None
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


class WorkspaceMemberResponse(BaseModel):
    """工作空间成员信息"""
    user_id: str
    username: str
    display_name: str | None
    role: str       # owner | member
    joined_at: str | None


class WorkspaceMemberListResponse(BaseModel):
    items: list[WorkspaceMemberResponse]
    total: int


class AddMemberRequest(BaseModel):
    """添加工作空间成员请求"""
    user_id: str
