"""Token 黑名单定时清理 — 删除已过期的黑名单记录，避免表无限增长。

过期的 Token 已被 JWT 自身的 exp 拒绝，黑名单记录仅在 Token 有效期内有意义，
过期后可安全删除。
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone

from sqlalchemy import delete

from apps.server.db.session import async_session_factory
from apps.server.models.token_blacklist import TokenBlacklist

logger = logging.getLogger(__name__)


async def _cleanup_expired_tokens() -> int:
    """删除所有 expires_at < now() 的黑名单记录，返回删除行数。"""
    async with async_session_factory() as session:
        result = await session.execute(
            delete(TokenBlacklist).where(
                TokenBlacklist.expires_at < datetime.now(timezone.utc)
            )
        )
        await session.commit()
        return result.rowcount  # type: ignore[return-value]


async def _cleanup_loop(interval_seconds: int) -> None:
    """后台循环：每隔 interval_seconds 执行一次清理。"""
    while True:
        try:
            await asyncio.sleep(interval_seconds)
            deleted = await _cleanup_expired_tokens()
            if deleted > 0:
                logger.info("Token 黑名单清理完成：删除 %d 条过期记录", deleted)
        except asyncio.CancelledError:
            logger.info("Token 黑名单清理任务已取消")
            break
        except Exception:
            logger.exception("Token 黑名单清理异常")


def start_token_cleanup(interval_seconds: int = 3600) -> asyncio.Task[None]:
    """启动清理后台任务，返回 Task 对象用于后续取消。"""
    return asyncio.create_task(_cleanup_loop(interval_seconds))


async def stop_token_cleanup(task: asyncio.Task[None]) -> None:
    """优雅停止清理任务。"""
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
