"""IAMA Token 定期校验 — 批量检查 SSO 用户的 IAMA token 是否仍有效。

与 token_cleanup.py 模式一致：后台定时任务，每小时执行一次。
失效的用户清空 iama_access_token，其活跃的本地 JWT 将在下次 refresh 时被拒绝。
"""

from __future__ import annotations

import asyncio
import logging

from sqlalchemy import select, update

from apps.server.db.session import async_session_factory
from apps.server.models.enums import AuthSource, UserStatus
from apps.server.models.user import User
from apps.server.services.iama_service import IAMAService

logger = logging.getLogger(__name__)


async def _check_iama_tokens() -> tuple[int, int]:
    """批量校验活跃 SSO 用户的 IAMA token。返回 (检查数, 失效数)。"""
    async with async_session_factory() as session:
        # 查询有 IAMA token 的活跃 SSO 用户
        result = await session.execute(
            select(User.id, User.username, User.iama_access_token).where(
                User.auth_source == AuthSource.IAMA,
                User.iama_access_token.isnot(None),
                User.iama_access_token != "",
                User.status == UserStatus.ACTIVE,
            )
        )
        rows = result.all()

        if not rows:
            return 0, 0

        # 并发校验 token，限制最大并发数防止压垮 IAMA 服务
        sem = asyncio.Semaphore(50)

        async def _check_with_limit(token: str) -> bool:
            async with sem:
                return await IAMAService.check_token(token)

        check_results = await asyncio.gather(
            *(_check_with_limit(token) for _, _, token in rows),
            return_exceptions=True,
        )

        expired_ids: list = []
        for (user_id, username, _), valid in zip(rows, check_results):
            if isinstance(valid, Exception) or not valid:
                expired_ids.append(user_id)
                logger.info("IAMA token 已失效: username=%s", username)

        # 批量更新失效用户
        if expired_ids:
            await session.execute(
                update(User)
                .where(User.id.in_(expired_ids))
                .values(iama_access_token=None)
            )
            await session.commit()

        return len(rows), len(expired_ids)


async def _check_loop(interval_seconds: int) -> None:
    """后台循环：每隔 interval_seconds 执行一次校验。"""
    while True:
        try:
            await asyncio.sleep(interval_seconds)
            checked, expired = await _check_iama_tokens()
            if checked > 0:
                logger.info(
                    "IAMA token 定期校验完成：检查 %d 个用户，%d 个已失效",
                    checked,
                    expired,
                )
        except asyncio.CancelledError:
            logger.info("IAMA token 定期校验任务已取消")
            break
        except Exception:
            logger.exception("IAMA token 定期校验异常")


def start_iama_token_check(interval_seconds: int = 3600) -> asyncio.Task[None]:
    """启动 IAMA token 校验后台任务，返回 Task 对象用于后续取消。"""
    return asyncio.create_task(_check_loop(interval_seconds))


async def stop_iama_token_check(task: asyncio.Task[None]) -> None:
    """优雅停止校验任务。"""
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
