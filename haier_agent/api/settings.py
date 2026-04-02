"""设置管理 API — 查看和修改 Agent 运行时配置。

配置持久化到 ~/.haier-agent/.env，修改后热重载（端口除外）。
"""

from __future__ import annotations

import asyncio
import os
import re
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..config import get_settings, AppSettings
from ..server.security import verify_local_token
from ..utils.logger import get_logger

logger = get_logger(__name__)

# 防止并发写入 .env 文件
_env_lock = asyncio.Lock()


# ── 响应 / 请求模型 ──────────────────────────────────────────

class SettingsResponse(BaseModel):
    """返回给前端的设置（API Key 脱敏）。"""
    anthropic_api_key: str
    anthropic_base_url: str
    default_model: str
    server_url: str
    port: int
    sdk_max_turns: int
    chunk_size: int
    chunk_overlap: int
    max_file_size_mb: int
    log_level: str
    dev: bool


class SettingsUpdate(BaseModel):
    """前端提交的设置更新（仅包含允许修改的字段）。"""
    anthropic_api_key: str | None = None
    anthropic_base_url: str | None = None
    default_model: str | None = None
    server_url: str | None = None
    sdk_max_turns: int | None = None
    chunk_size: int | None = None
    chunk_overlap: int | None = None
    max_file_size_mb: int | None = None
    log_level: str | None = None


# ── 工具函数 ─────────────────────────────────────────────────

def _mask_key(key: str) -> str:
    """脱敏 API Key：保留前 6 位和后 4 位。"""
    if len(key) <= 12:
        return "*" * len(key) if key else ""
    return key[:6] + "*" * (len(key) - 10) + key[-4:]


def _env_file_path() -> Path:
    """用户级配置文件路径：~/.haier-agent/.env"""
    base = Path(os.environ.get("HAIER_DATA_DIR", Path.home() / ".haier-agent"))
    base.mkdir(parents=True, exist_ok=True)
    return base / ".env"


def _read_env_file(path: Path) -> dict[str, str]:
    """解析 .env 文件为 key-value 字典。"""
    result: dict[str, str] = {}
    if not path.exists():
        return result
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^([A-Z_][A-Z0-9_]*)=(.*)$", line, re.IGNORECASE)
        if m:
            result[m.group(1)] = m.group(2).strip().strip('"').strip("'")
    return result


def _write_env_file(path: Path, data: dict[str, str]) -> None:
    """将 key-value 字典写回 .env 文件。"""
    lines = [f"{k}={v}" for k, v in sorted(data.items())]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _reload_settings(updates: dict[str, str]) -> None:
    """将更新写入 .env 并刷新运行时配置（清除 lru_cache）。"""
    env_path = _env_file_path()
    env_data = _read_env_file(env_path)

    for key, value in updates.items():
        env_key = f"HAIER_{key.upper()}"
        env_data[env_key] = value
        # 同步到当前进程的环境变量，使下次 get_settings() 读到新值
        os.environ[env_key] = value

    _write_env_file(env_path, env_data)

    # 清除 lru_cache 使 get_settings() 重新加载
    get_settings.cache_clear()

    logger.info("settings_updated", keys=list(updates.keys()))


# ── 路由 ─────────────────────────────────────────────────────

def _build_response(s: AppSettings) -> SettingsResponse:
    """从 AppSettings 构建脱敏的 SettingsResponse。"""
    return SettingsResponse(
        anthropic_api_key=_mask_key(s.anthropic_api_key),
        anthropic_base_url=s.anthropic_base_url,
        default_model=s.default_model,
        server_url=s.server_url,
        port=s.port,
        sdk_max_turns=s.sdk_max_turns,
        chunk_size=s.chunk_size,
        chunk_overlap=s.chunk_overlap,
        max_file_size_mb=s.max_file_size_mb,
        log_level=s.log_level,
        dev=s.dev,
    )


def create_settings_router() -> APIRouter:
    router = APIRouter()

    @router.get("/settings", response_model=SettingsResponse)
    async def get_current_settings(
        _=Depends(verify_local_token),
    ) -> SettingsResponse:
        """获取当前设置（API Key 脱敏显示）。"""
        return _build_response(get_settings())

    @router.put("/settings", response_model=SettingsResponse)
    async def update_settings(
        body: SettingsUpdate,
        _=Depends(verify_local_token),
    ) -> SettingsResponse:
        """更新设置并持久化到 ~/.haier-agent/.env。

        API Key 如果传入的是脱敏值（含 *），则不更新。
        """
        updates: dict[str, str] = {}
        payload = body.model_dump(exclude_none=True)

        for field, value in payload.items():
            if field == "anthropic_api_key" and "*" in str(value):
                continue
            updates[field] = str(value)

        if updates:
            async with _env_lock:
                _reload_settings(updates)

        return _build_response(get_settings())

    return router
