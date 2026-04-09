"""海尔统一身份认证(IAMA)对接服务 — OAuth2 授权码模式。

替代 Java iam-auth-sdk-starter，通过 HTTP API 直接与 IAMA 交互。
核心接口：
  - POST /api/oauth/code/get/v2  授权码换 token + 用户信息
  - GET  /api/oauth/token/check   校验 token 有效性
"""

from __future__ import annotations

import base64
import json
import logging
import secrets
from typing import Any
from urllib.parse import quote

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.config import settings
from apps.server.models.enums import AuthSource, UserRole, UserStatus
from apps.server.models.user import User

logger = logging.getLogger(__name__)

# ── 复用 HTTP 客户端（与 embedding_service 同模式）────────────
_http_client: httpx.AsyncClient | None = None


def _get_http_client() -> httpx.AsyncClient:
    """获取可复用的 httpx 异步客户端，避免每次请求新建连接池。"""
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(
            timeout=15,
            verify=False,
            limits=httpx.Limits(max_connections=50, max_keepalive_connections=20),
        )
    return _http_client


def get_iama_config() -> dict[str, str]:
    """根据 settings.iama_env 返回当前环境的 IAMA 配置，从 config.py 统一读取。"""
    env = settings.iama_env
    if env not in ("test", "prod"):
        raise ValueError(f"未知的 IAMA 环境: {env}，可选值: test / prod")
    return {
        "login_host": getattr(settings, f"iama_{env}_login_host"),
        "auth_host": getattr(settings, f"iama_{env}_auth_host"),
        "client_id": getattr(settings, f"iama_{env}_client_id"),
        "client_secret": getattr(settings, f"iama_{env}_client_secret"),
    }


class IAMAService:
    """封装与海尔 IAMA 系统的所有交互。"""

    # ── 构建登录跳转 URL ─────────────────────────────────────

    @staticmethod
    def build_login_url(redirect_uri: str, state: str | None = None) -> tuple[str, str]:
        """构建 IAMA 登录页跳转 URL。

        返回 (authorize_url, state)。state 为空时自动生成随机值。
        """
        cfg = get_iama_config()
        if not state:
            state = secrets.token_urlsafe(32)
        url = (
            f"{cfg['login_host']}"
            f"?responseType=code"
            f"&client_id={cfg['client_id']}"
            f"&redirect_uri={quote(redirect_uri, safe='')}"
            f"&state={quote(state, safe='')}"
        )
        return url, state

    # ── 桌面端：账号密码换令牌和授权码 ────────────────────────

    @staticmethod
    def _encode_credential(username: str, password: str) -> str:
        """按 IAMA 桌面端规范编码凭证。

        编码步骤（与文档请求示例一致）：
        1. 密码 base64 编码
        2. 构建 JSON: {"subject": "工号", "password": "base64密码", "type": 1}
        3. 整个 JSON 字符串 base64 编码
        """
        password_b64 = base64.b64encode(password.encode()).decode()
        credential_json = json.dumps(
            {"subject": username, "password": password_b64, "type": 1},
        )
        return base64.b64encode(credential_json.encode()).decode()

    @staticmethod
    async def authorize_with_password(
        username: str, password: str, redirect_uri: str,
    ) -> dict[str, Any]:
        """桌面端模式：用账号密码直接换取 IAMA access_token + 授权码。

        适用于无法使用浏览器跳转的场景（如本地 web 端、桌面客户端）。
        调用 IAMA GET /api/oauth/authorize 接口。

        返回 IAMA 原始响应 data: { access_token, code }
        """
        cfg = get_iama_config()
        credential = IAMAService._encode_credential(username, password)
        url = f"{cfg['auth_host']}/oauth/authorize"
        params = {
            "client_id": cfg["client_id"],
            "credential": credential,
            "response_type": "code",
            "redirect_uri": redirect_uri,
            "loginType": "2",
        }
        headers = {"Application-Key": cfg["client_id"]}

        client = _get_http_client()
        resp = await client.get(url, params=params, headers=headers)
        resp.raise_for_status()
        body = resp.json()

        if body.get("resultCode") != "0":
            logger.error("IAMA 密码认证失败: %s", body)
            raise RuntimeError(f"IAMA 认证失败: {body.get('resultMsg', '账号或密码错误')}")

        data = body.get("data")
        if not data or not data.get("access_token"):
            raise RuntimeError("IAMA 未返回有效的 access_token")

        return data

    # ── 授权码换 token + 用户信息 ────────────────────────────

    @staticmethod
    async def exchange_code(code: str) -> dict[str, Any]:
        """调用 IAMA /api/oauth/code/get/v2，用授权码换取 access_token 和用户信息。

        返回 IAMA 原始响应 data 字段：{ access_token, account: {...} }
        """
        cfg = get_iama_config()
        url = f"{cfg['auth_host']}/oauth/code/get/v2"
        payload = {
            "code": code,
            "client_id": cfg["client_id"],
            "client_secret": cfg["client_secret"],
        }
        client = _get_http_client()
        resp = await client.post(url, json=payload)
        resp.raise_for_status()
        body = resp.json()

        if body.get("resultCode") != "0":
            logger.error("IAMA 授权码换 token 失败: %s", body)
            raise RuntimeError(f"IAMA 接口错误: {body.get('resultMsg', '未知错误')}")

        data = body.get("data")
        if not data or not data.get("access_token"):
            raise RuntimeError("IAMA 未返回有效的 access_token")

        return data

    # ── 校验 token 有效性 ────────────────────────────────────

    @staticmethod
    async def check_token(access_token: str) -> bool:
        """调用 IAMA /api/oauth/token/check，校验 token 是否仍然有效。"""
        cfg = get_iama_config()
        url = f"{cfg['auth_host']}/oauth/token/check"
        params = {"client_id": cfg["client_id"]}
        headers = {
            "Application-Key": cfg["client_id"],
            "Access-Token": access_token,
        }
        try:
            client = _get_http_client()
            resp = await client.get(url, params=params, headers=headers)
            resp.raise_for_status()
            body = resp.json()
            return body.get("data") is True
        except Exception:
            logger.exception("IAMA token 校验请求异常")
            return False

    # ── 查找或创建本地用户 ───────────────────────────────────

    @staticmethod
    async def find_or_create_user(
        db: AsyncSession,
        iama_data: dict[str, Any],
    ) -> User:
        """根据 IAMA 返回的 account 对象查找或创建本地用户。

        匹配优先级：
        1. iama_user_id 精确匹配（已关联的 SSO 用户）
        2. username == account.userName（本地同工号用户，自动关联）
        3. 都没有则创建新用户
        """
        access_token = iama_data.get("access_token", "")
        account: dict[str, Any] = iama_data.get("account", {})

        iama_user_id = str(account.get("id", ""))
        iama_username = account.get("userName", "")
        nick_name = account.get("nickName", "")
        email = account.get("email", "")

        # ① 按 iama_user_id 查找
        if iama_user_id:
            result = await db.execute(
                select(User).where(User.iama_user_id == iama_user_id)
            )
            user = result.scalar_one_or_none()
            if user:
                # 更新可能变更的信息
                user.display_name = nick_name or user.display_name
                if email:
                    user.email = email
                user.iama_access_token = access_token
                user.iama_username = iama_username or user.iama_username
                return user

        # ② 按 username 匹配（自动关联本地同工号用户）
        if iama_username:
            result = await db.execute(
                select(User).where(User.username == iama_username)
            )
            user = result.scalar_one_or_none()
            if user:
                user.iama_user_id = iama_user_id
                user.iama_username = iama_username
                user.auth_source = AuthSource.IAMA
                user.iama_access_token = access_token
                user.display_name = nick_name or user.display_name
                if email:
                    user.email = email
                return user

        # ③ 创建新用户
        # 处理 email 为空的情况
        user_email = email or f"{iama_username}@haier.com"
        # 确保 email 唯一：若已存在则加后缀
        existing = await db.execute(select(User).where(User.email == user_email))
        if existing.scalar_one_or_none():
            user_email = f"{iama_username}.{iama_user_id[-6:]}@haier.com"

        user = User(
            username=iama_username or f"iama_{iama_user_id}",
            email=user_email,
            password_hash="",
            display_name=nick_name or iama_username,
            role=UserRole.USER,
            status=UserStatus.ACTIVE,
            iama_user_id=iama_user_id,
            iama_username=iama_username,
            auth_source=AuthSource.IAMA,
            iama_access_token=access_token,
        )
        db.add(user)
        await db.flush()
        return user
