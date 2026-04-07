from __future__ import annotations

from pydantic import BaseModel

from apps.server.models.enums import UserRole


class LoginRequest(BaseModel):
    username: str
    password: str


class RegisterRequest(BaseModel):
    username: str
    email: str
    password: str
    display_name: str | None = None
    role: UserRole = UserRole.USER


class RefreshRequest(BaseModel):
    refresh_token: str


class ChangePasswordRequest(BaseModel):
    old_password: str
    new_password: str


class UserResponse(BaseModel):
    id: str
    username: str
    email: str
    display_name: str | None
    role: str
    status: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserResponse | None = None


class LogoutRequest(BaseModel):
    access_token: str
    refresh_token: str | None = None


class TokenPayload(BaseModel):
    jti: str | None = None
    sub: str
    role: str | None = None
    type: str
    iat: float
    exp: float
