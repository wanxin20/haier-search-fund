"""Cloud API client wrapper — handles auth headers and base URL.

[云端已禁用]
本模块原先用于调用后端 apps/server 的 HTTP API（登录、文件下载等）。
当前已将所有实际的 HTTP 请求注释掉，改为抛出 RuntimeError，以便 Agent 完全
脱离云端后端独立运行。保留类结构和方法签名，避免其它模块 import 失败。
恢复方法：取消下方各方法中注释掉的原实现即可。
"""

from __future__ import annotations

from typing import Any

# [云端已禁用] httpx 不再用于云端调用；保留 import 仅为保持类签名兼容
# import httpx

from ..config import AppSettings
# [云端已禁用] 云端 token 不再需要
# from .auth import get_api_token
from ..utils.logger import get_logger

logger = get_logger(__name__)


_CLOUD_DISABLED_MSG = "云端服务已禁用（haier_agent 独立运行模式）"


class CloudClient:
    """Async HTTP client for the newclaw cloud API.

    [云端已禁用] 所有方法均直接抛出 RuntimeError。
    """

    def __init__(self, settings: AppSettings):
        self.base_url = (settings.server_url or "").rstrip("/")
        # [云端已禁用] 不再创建 httpx 客户端
        # self._client = httpx.AsyncClient(timeout=15.0)
        self._client = None
        logger.info("cloud_client_disabled", base_url=self.base_url or "<empty>")

    def _headers(self, extra: dict[str, str] | None = None) -> dict[str, str]:
        # [云端已禁用] 不再附加 Authorization 头
        headers: dict[str, str] = {"Content-Type": "application/json"}
        # token = get_api_token()
        # if token:
        #     headers["Authorization"] = f"Bearer {token}"
        if extra:
            headers.update(extra)
        return headers

    async def get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        # [云端已禁用] 原实现：
        # url = f"{self.base_url}{path}"
        # resp = await self._client.get(url, headers=self._headers(), params=params)
        # resp.raise_for_status()
        # return resp.json()
        raise RuntimeError(_CLOUD_DISABLED_MSG)

    async def post(
        self,
        path: str,
        payload: dict[str, Any],
        headers: dict[str, str] | None = None,
    ) -> Any:
        # [云端已禁用] 原实现：
        # url = f"{self.base_url}{path}"
        # resp = await self._client.post(
        #     url, headers=self._headers(headers), json=payload
        # )
        # resp.raise_for_status()
        # return resp.json()
        raise RuntimeError(_CLOUD_DISABLED_MSG)

    async def put(self, path: str, payload: dict[str, Any]) -> Any:
        # [云端已禁用] 原实现：
        # url = f"{self.base_url}{path}"
        # resp = await self._client.put(url, headers=self._headers(), json=payload)
        # resp.raise_for_status()
        # return resp.json()
        raise RuntimeError(_CLOUD_DISABLED_MSG)

    async def delete(self, path: str, params: dict[str, Any] | None = None) -> Any:
        # [云端已禁用] 原实现：
        # url = f"{self.base_url}{path}"
        # resp = await self._client.delete(url, headers=self._headers(), params=params)
        # resp.raise_for_status()
        # return resp.json()
        raise RuntimeError(_CLOUD_DISABLED_MSG)

    async def close(self) -> None:
        """Close the persistent HTTP client. Call on app shutdown.

        [云端已禁用] 无持久连接可关闭，空实现。
        """
        # if self._client is not None:
        #     await self._client.aclose()
        return None
