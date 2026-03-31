from __future__ import annotations

from pydantic import BaseModel

from apps.server.models.enums import UserRole, UserStatus


class UserListItem(BaseModel):
    id: str
    username: str
    email: str
    display_name: str | None
    role: str
    status: str
    created_at: str | None


class UserListResponse(BaseModel):
    items: list[UserListItem]
    total: int


class UserUpdate(BaseModel):
    display_name: str | None = None
    email: str | None = None
    role: UserRole | None = None


class ResetPasswordRequest(BaseModel):
    new_password: str


class StatusUpdate(BaseModel):
    status: UserStatus


class RoleUpdate(BaseModel):
    role: UserRole


class UserStatusResponse(BaseModel):
    id: str
    status: str


class UserRoleResponse(BaseModel):
    id: str
    role: str
