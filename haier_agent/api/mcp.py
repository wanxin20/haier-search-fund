"""MCP 配置 API — 安装/查看/删除本地 MCP 服务配置。

前端从云端获取已启用 MCP 配置后，通过此接口写入本地文件，
Agent 对话时直接读取本地文件传给 SDK，无需运行时调云端。
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..engine.tools import (
    read_mcp_config,
    write_mcp_config,
    delete_mcp_config,
    get_mcp_config_path,
)
from ..server.security import verify_local_token
from ..utils.logger import get_logger

logger = get_logger(__name__)


# ── 请求/响应模型 ──────────────────────────────────────────────


class McpInstallRequest(BaseModel):
    """安装 MCP 配置的请求体，格式同 /api/mcp-services/enabled 响应。"""
    mcpServers: dict[str, dict[str, Any]]


class McpConfigResponse(BaseModel):
    """当前本地 MCP 配置状态。"""
    installed: bool
    path: str
    server_count: int
    servers: dict[str, dict[str, Any]]


# ── 路由 ──────────────────────────────────────────────────────


def create_mcp_router() -> APIRouter:
    router = APIRouter()

    @router.get("/mcp/config", response_model=McpConfigResponse)
    async def get_config(_=Depends(verify_local_token)) -> McpConfigResponse:
        """查看当前本地 MCP 配置。"""
        config = read_mcp_config()
        servers = config.get("mcpServers", {}) if config else {}
        return McpConfigResponse(
            installed=config is not None,
            path=str(get_mcp_config_path()),
            server_count=len(servers),
            servers=servers,
        )

    @router.post("/mcp/install", response_model=McpConfigResponse)
    async def install_config(
        body: McpInstallRequest,
        _=Depends(verify_local_token),
    ) -> McpConfigResponse:
        """安装 MCP 配置到本地文件。

        接收云端 /api/mcp-services/enabled 格式的配置，
        写入 ~/.haier-agent/mcp_servers.json。
        """
        config = {"mcpServers": body.mcpServers}
        write_mcp_config(config)
        logger.info("mcp_installed", count=len(body.mcpServers),
                     slugs=list(body.mcpServers.keys()))
        return McpConfigResponse(
            installed=True,
            path=str(get_mcp_config_path()),
            server_count=len(body.mcpServers),
            servers=body.mcpServers,
        )

    @router.delete("/mcp/config")
    async def remove_config(_=Depends(verify_local_token)) -> dict[str, bool]:
        """删除本地 MCP 配置文件。"""
        deleted = delete_mcp_config()
        return {"ok": deleted}

    return router
