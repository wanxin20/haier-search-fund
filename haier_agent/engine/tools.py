"""MCP 服务配置 — 读取本地 JSON 文件，传给 Claude Agent SDK。

模仿 Claude Code 的本地文件驱动方式：
  ~/.haier-agent/mcp_servers.json

文件格式与 Claude Code settings.json 一致：
  {"mcpServers": {"slug": {"type": "sse", "url": "...", ...}}}

SDK 的 ClaudeAgentOptions.mcp_servers 直接接受文件路径，
由 CLI --mcp-config 读取并连接 MCP 服务器。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ..config import get_base_dir
from ..utils.logger import get_logger

logger = get_logger(__name__)

# ── 路径常量 ──────────────────────────────────────────────────────

MCP_CONFIG_FILE = "mcp_servers.json"


def get_mcp_config_path() -> Path:
    """MCP 配置文件完整路径：~/.haier-agent/mcp_servers.json"""
    return get_base_dir() / MCP_CONFIG_FILE


# ── 读写 ──────────────────────────────────────────────────────────


def read_mcp_config() -> dict[str, Any] | None:
    """读取本地 MCP 配置文件，返回解析后的 dict 或 None。"""
    path = get_mcp_config_path()
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        servers = data.get("mcpServers", {})
        if not servers:
            return None
        return data
    except Exception as exc:
        logger.warning("mcp_config_read_error", path=str(path), error=str(exc))
        return None


def write_mcp_config(config: dict[str, Any]) -> Path:
    """写入 MCP 配置到本地文件，返回文件路径。"""
    path = get_mcp_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(config, indent=2, ensure_ascii=False), encoding="utf-8")
    logger.info("mcp_config_written", path=str(path))
    return path


def delete_mcp_config() -> bool:
    """删除本地 MCP 配置文件。"""
    path = get_mcp_config_path()
    if path.exists():
        path.unlink()
        logger.info("mcp_config_deleted", path=str(path))
        return True
    return False


# ── SDK 接口 ──────────────────────────────────────────────────────


def build_mcp_servers() -> str | None:
    """构建 MCP 服务器配置，传入 ClaudeAgentOptions.mcp_servers。

    返回本地配置文件路径（str），SDK 通过 --mcp-config 读取。
    文件不存在或为空时返回 None。
    """
    config = read_mcp_config()
    if not config:
        return None

    servers = config.get("mcpServers", {})
    logger.info("mcp_servers_loaded", count=len(servers), slugs=list(servers.keys()))
    return str(get_mcp_config_path())
