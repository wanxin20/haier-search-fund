"""SSO 单点登录路由 — 对接海尔 IAMA 统一身份认证。

提供三个端点：
  GET  /api/sso/authorize       — 获取 IAMA 登录页跳转 URL（admin 端浏览器跳转模式）
  POST /api/sso/callback        — 接收授权码，换取 token，签发本地 JWT
  POST /api/sso/password-login  — 桌面端模式：账号密码直接认证（web 本地端口场景）
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import create_access_token, create_refresh_token
from apps.server.middleware.errors import AppError
from apps.server.schemas.auth import (
    SSOAuthorizeResponse,
    SSOCallbackRequest,
    SSOPasswordLoginRequest,
    TokenResponse,
    UserResponse,
)
from apps.server.models.enums import AuthSource
from apps.server.models.user import User
from apps.server.services.iama_service import IAMAService
from apps.server.utils.audit import add_audit_log
from apps.server.utils.request import get_client_ip, get_user_agent

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/sso", tags=["sso"])


def _build_token_response(user: User) -> TokenResponse:
    """根据本地用户对象签发 JWT 并构建统一响应。"""
    access_token = create_access_token(str(user.id), user.role)
    refresh_token = create_refresh_token(str(user.id))
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        user=UserResponse(
            id=str(user.id),
            username=user.username,
            email=user.email,
            display_name=user.display_name,
            role=user.role,
            status=user.status,
            auth_source=user.auth_source,
        ),
    )


@router.get("/authorize")
async def sso_authorize(
    redirect_uri: str = Query(..., description="登录成功后的前端回调地址"),
    state: str | None = Query(None, description="透传状态，防 CSRF"),
) -> SSOAuthorizeResponse:
    """获取 IAMA 授权跳转 URL。前端调用后将浏览器跳转到返回的 URL。"""
    authorize_url, generated_state = IAMAService.build_login_url(redirect_uri, state)
    return SSOAuthorizeResponse(authorize_url=authorize_url, state=generated_state)


@router.post("/callback")
async def sso_callback(
    body: SSOCallbackRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """SSO 回调 — 用 IAMA 授权码换取本地 JWT。

    流程：授权码 → IAMA token + 用户信息 → 查找/创建本地用户 → 签发本地 JWT
    """
    ip_address = get_client_ip(request)
    user_agent = get_user_agent(request)

    try:
        # ① 调 IAMA API：授权码换 token + 用户信息
        iama_data = await IAMAService.exchange_code(body.code)
    except Exception as e:
        logger.error("IAMA 授权码换 token 失败: %s", e)
        add_audit_log(
            db,
            user_id=None,
            action="SSO_LOGIN_FAILED",
            resource_type="auth",
            detail={"reason": str(e), "code": body.code},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        raise AppError(
            code="SSO_CODE_EXCHANGE_FAILED",
            message="海尔认证服务通信失败，请重试",
            status_code=502,
        )

    # ② 查找或创建本地用户
    user = await IAMAService.find_or_create_user(db, iama_data)

    # ③ 审计日志
    account = iama_data.get("account", {})
    add_audit_log(
        db,
        user_id=user.id,
        action="SSO_LOGIN_SUCCESS",
        resource_type="auth",
        resource_id=user.username,
        detail={
            "iama_username": account.get("userName", ""),
            "iama_nick_name": account.get("nickName", ""),
            "auth_source": AuthSource.IAMA,
        },
        ip_address=ip_address,
        user_agent=user_agent,
    )

    logger.info("SSO 登录成功: username=%s, iama_user=%s", user.username, account.get("userName"))

    return _build_token_response(user)


@router.post("/password-login")
async def sso_password_login(
    body: SSOPasswordLoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """桌面端模式 SSO 登录 — 用 IAMA 账号密码直接认证。

    适用于无法使用浏览器跳转的场景（本地 web 端、桌面客户端）。
    流程：账号密码 → IAMA 认证 → 获取授权码 → 换取用户信息 → 签发本地 JWT
    """
    ip_address = get_client_ip(request)
    user_agent = get_user_agent(request)

    # ① 用账号密码换取 IAMA access_token + 授权码
    try:
        # redirect_uri 仅作 IAMA 接口必填参数，桌面端模式不会实际跳转
        authorize_data = await IAMAService.authorize_with_password(
            body.username, body.password, redirect_uri="http://localhost/sso/callback",
        )
    except Exception as e:
        logger.error("IAMA 密码认证失败: username=%s, error=%s", body.username, e)
        add_audit_log(
            db,
            user_id=None,
            action="SSO_PASSWORD_LOGIN_FAILED",
            resource_type="auth",
            detail={"reason": str(e), "username": body.username},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        raise AppError(
            code="SSO_AUTH_FAILED",
            message="海尔统一身份认证失败，请检查账号密码",
            status_code=401,
        )

    # ② 用授权码换取完整用户信息
    code = authorize_data.get("code", "")
    if not code:
        raise AppError(
            code="SSO_AUTH_FAILED",
            message="IAMA 未返回授权码",
            status_code=502,
        )

    try:
        iama_data = await IAMAService.exchange_code(code)
    except Exception as e:
        logger.error("IAMA 授权码换 token 失败: %s", e)
        raise AppError(
            code="SSO_CODE_EXCHANGE_FAILED",
            message="海尔认证服务通信失败，请重试",
            status_code=502,
        )

    # ③ 查找或创建本地用户
    user = await IAMAService.find_or_create_user(db, iama_data)

    # ④ 审计日志
    account = iama_data.get("account", {})
    add_audit_log(
        db,
        user_id=user.id,
        action="SSO_PASSWORD_LOGIN_SUCCESS",
        resource_type="auth",
        resource_id=user.username,
        detail={
            "iama_username": account.get("userName", ""),
            "iama_nick_name": account.get("nickName", ""),
            "auth_source": AuthSource.IAMA,
            "login_mode": "password",
        },
        ip_address=ip_address,
        user_agent=user_agent,
    )

    logger.info(
        "SSO 密码登录成功: username=%s, iama_user=%s",
        user.username, account.get("userName"),
    )

    return _build_token_response(user)
