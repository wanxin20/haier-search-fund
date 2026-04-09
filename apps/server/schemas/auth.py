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
    auth_source: str | None = None


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserResponse | None = None


class LogoutRequest(BaseModel):
    access_token: str
    refresh_token: str | None = None


class SSOAuthorizeResponse(BaseModel):
    authorize_url: str
    state: str


class SSOCallbackRequest(BaseModel):
    code: str
    state: str | None = None


class SSOPasswordLoginRequest(BaseModel):
    """桌面端模式 SSO 登录 — 用 IAMA 账号密码直接认证。"""
    username: str
    password: str


class TokenPayload(BaseModel):
    jti: str | None = None
    sub: str
    role: str | None = None
    type: str
    iat: float
    exp: float
