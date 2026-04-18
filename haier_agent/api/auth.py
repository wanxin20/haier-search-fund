"""Authentication endpoints -- login, logout, me."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..server.security import verify_local_token, verify_local_token_ignore_expiry, generate_local_token
from ..sync.cloud_client import CloudClient
from ..sync.auth import (
    store_api_token,
    store_refresh_token,
    delete_api_token,
    get_api_token,
)
from ..config import get_settings
from ..utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(prefix="/agent/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    ok: bool
    user: dict | None = None
    cloud_token: str | None = None
    cloud_refresh_token: str | None = None
    server_url: str | None = None
    error: str | None = None


@router.post("/login", response_model=LoginResponse)
async def login(req: LoginRequest, _=Depends(verify_local_token)):
    """Login to the cloud server and store tokens locally.

    [云端已禁用] 直接返回错误，不再调用远程登录接口。
    原实现：调用 apps/server 的 /api/auth/login 获取 token 并写入 keyring。
    """
    # settings = get_settings()
    # client = CloudClient(settings)
    # try:
    #     data = await client.post(
    #         "/api/auth/login",
    #         {"username": req.username, "password": req.password},
    #     )
    #     token = data.get("access_token", "")
    #     refresh = data.get("refresh_token", "")
    #     if not token:
    #         return LoginResponse(ok=False, error="No token in response")
    #
    #     store_api_token(token)
    #     if refresh:
    #         store_refresh_token(refresh)
    #
    #     # TokenResponse already includes user object
    #     user_data = data.get("user")
    #     if not user_data:
    #         user_data = await client.get("/api/auth/me")
    #     return LoginResponse(
    #         ok=True,
    #         user=user_data,
    #         cloud_token=token,
    #         cloud_refresh_token=refresh or None,
    #         server_url=settings.server_url,
    #     )
    # except Exception as exc:
    #     logger.warning("login_failed", error=str(exc))
    #     return LoginResponse(ok=False, error=str(exc))
    # finally:
    #     await client.close()
    logger.info("login_blocked_cloud_disabled", username=req.username)
    return LoginResponse(ok=False, error="云端服务已禁用")


@router.post("/logout")
async def logout(_=Depends(verify_local_token)):
    """Clear stored cloud tokens."""
    delete_api_token()
    return {"ok": True}


@router.get("/me")
async def me(_=Depends(verify_local_token)):
    """Get current user info from cloud server.

    [云端已禁用] 直接返回 501，不再调用远程 /api/auth/me。
    """
    # token = get_api_token()
    # if not token:
    #     raise HTTPException(status_code=401, detail="Not logged in to cloud")
    #
    # settings = get_settings()
    # client = CloudClient(settings)
    # try:
    #     user_data = await client.get("/api/auth/me")
    #     return {"ok": True, "user": user_data}
    # except Exception as exc:
    #     logger.warning("me_failed", error=str(exc))
    #     raise HTTPException(status_code=401, detail=str(exc))
    # finally:
    #     await client.close()
    raise HTTPException(status_code=501, detail="云端服务已禁用")


@router.get("/status")
async def auth_status(_=Depends(verify_local_token)):
    """Check if cloud auth token exists (without validating it)."""
    token = get_api_token()
    return {"authenticated": token is not None}


class SyncTokenRequest(BaseModel):
    cloud_token: str
    cloud_refresh_token: str | None = None


@router.post("/sync-token")
async def sync_token(req: SyncTokenRequest, _=Depends(verify_local_token)):
    """前端直连云端登录后，把 token 同步给 haier_agent 存入 keyring。"""
    store_api_token(req.cloud_token)
    if req.cloud_refresh_token:
        store_refresh_token(req.cloud_refresh_token)
    logger.info("cloud_token_synced")
    return {"ok": True}


@router.post("/token/refresh")
async def refresh_local_token(_=Depends(verify_local_token_ignore_expiry)):
    """Rotate the local Bearer token.

    Accepts the current (possibly expired) token so that long-running clients
    can obtain a fresh token without restarting the agent process.
    """
    new_token = generate_local_token()
    return {"token": new_token}
