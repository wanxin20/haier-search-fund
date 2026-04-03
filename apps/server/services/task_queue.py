"""异步任务队列服务 — 基于数据库的可靠任务调度。

核心机制：
- 入队：写入 async_tasks 表（pending 状态），立即返回
- 领取：SELECT ... FOR UPDATE SKIP LOCKED 原子领取，多 Worker 安全
- 执行：调用注册的 handler 函数，捕获异常
- 重试：失败后指数退避（30s * 2^retry_count），超过 max_retries 标记 failed
- 超时：locked_at 超过 LOCK_TIMEOUT_SECONDS 自动释放回 pending
- Worker：后台协程轮询，服务启动时自动拉起
"""

from __future__ import annotations

import asyncio
import logging
import os
import traceback
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import async_session_factory
from apps.server.middleware.errors import BusinessError, NotFoundError
from apps.server.models.async_task import AsyncTask
from apps.server.models.enums import AsyncTaskStatus, AsyncTaskType

logger = logging.getLogger(__name__)

# ── 常量 ──────────────────────────────────────────────────────

POLL_INTERVAL_SECONDS: float = 2.0          # 轮询基础间隔
MAX_POLL_INTERVAL_SECONDS: float = 30.0     # 空闲最大间隔
LOCK_TIMEOUT_SECONDS: int = 600             # 任务锁超时（10 分钟）
RETRY_BASE_DELAY_SECONDS: int = 30          # 重试基础延迟
MAX_ERROR_LENGTH: int = 4000                # 错误信息最大长度


def _get_worker_id() -> str:
    """延迟获取 Worker 标识，避免 pre-fork 场景下 PID 相同。"""
    return f"worker-{os.getpid()}"


# ── Handler 注册表 ────────────────────────────────────────────

TaskHandler = Callable[[AsyncSession, dict[str, Any]], Awaitable[dict[str, Any] | None]]

_handlers: dict[str, TaskHandler] = {}


def register_handler(task_type: AsyncTaskType, handler: TaskHandler) -> None:
    """注册任务处理函数。新增任务类型只需在此注册对应 handler。"""
    _handlers[task_type] = handler
    logger.info("注册任务 handler: %s", task_type)


# ── 入队 ──────────────────────────────────────────────────────


class TaskQueueService:
    """任务队列操作（入队/查询/重试/取消）。"""

    @staticmethod
    async def enqueue(
        db: AsyncSession,
        task_type: AsyncTaskType,
        payload: dict[str, Any],
        priority: int = 0,
        max_retries: int = 3,
    ) -> AsyncTask:
        """将任务入队（写入 pending 状态记录）。

        任务与调用方的事务一起 commit，保证业务数据和任务的原子性。
        """
        task = AsyncTask(
            task_type=task_type,
            payload=payload,
            priority=priority,
            max_retries=max_retries,
        )
        db.add(task)
        await db.flush()
        logger.info("任务入队: id=%s, type=%s", task.id, task_type)
        return task

    @staticmethod
    async def get_task(db: AsyncSession, task_id: UUID) -> AsyncTask | None:
        """按 ID 查询任务。"""
        result = await db.execute(select(AsyncTask).where(AsyncTask.id == task_id))
        return result.scalar_one_or_none()

    @staticmethod
    async def retry_task(db: AsyncSession, task_id: UUID) -> AsyncTask:
        """手动重试失败/取消的任务：重置为 pending 状态。"""
        result = await db.execute(select(AsyncTask).where(AsyncTask.id == task_id))
        task: AsyncTask | None = result.scalar_one_or_none()
        if not task:
            raise NotFoundError("任务不存在")
        if task.status not in (AsyncTaskStatus.FAILED, AsyncTaskStatus.CANCELLED):
            raise BusinessError(message="只有失败或已取消的任务可以重试")
        task.status = AsyncTaskStatus.PENDING
        task.retry_count = 0
        task.error = None
        task.locked_at = None
        task.locked_by = None
        task.run_after = datetime.now(timezone.utc)
        await db.flush()
        logger.info("手动重试任务: id=%s", task_id)
        return task

    @staticmethod
    async def cancel_task(db: AsyncSession, task_id: UUID) -> AsyncTask:
        """取消待执行的任务。"""
        result = await db.execute(select(AsyncTask).where(AsyncTask.id == task_id))
        task: AsyncTask | None = result.scalar_one_or_none()
        if not task:
            raise NotFoundError("任务不存在")
        if task.status not in (AsyncTaskStatus.PENDING, AsyncTaskStatus.FAILED):
            raise BusinessError(message="只有待执行或失败的任务可以取消")
        task.status = AsyncTaskStatus.CANCELLED
        task.locked_at = None
        task.locked_by = None
        await db.flush()
        logger.info("任务已取消: id=%s", task_id)
        return task

    @staticmethod
    async def list_tasks(
        db: AsyncSession,
        status: AsyncTaskStatus | None = None,
        task_type: AsyncTaskType | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[AsyncTask], int]:
        """查询任务列表，支持状态和类型过滤。"""
        q = select(AsyncTask)
        count_q = select(func.count()).select_from(AsyncTask)
        if status:
            q = q.where(AsyncTask.status == status)
            count_q = count_q.where(AsyncTask.status == status)
        if task_type:
            q = q.where(AsyncTask.task_type == task_type)
            count_q = count_q.where(AsyncTask.task_type == task_type)
        total: int = (await db.execute(count_q)).scalar() or 0
        result = await db.execute(
            q.order_by(AsyncTask.created_at.desc()).offset(offset).limit(limit),
        )
        return list(result.scalars().all()), total


# ── Worker 核心逻辑 ──────────────────────────────────────────


def _truncate_error(error_text: str) -> str:
    """截断错误信息，防止存储过大。"""
    if len(error_text) <= MAX_ERROR_LENGTH:
        return error_text
    return "...(truncated)\n" + error_text[-MAX_ERROR_LENGTH:]


async def _release_stale_locks() -> None:
    """释放超时的任务锁 — running 状态但 locked_at 超过阈值的任务重置为 pending。"""
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=LOCK_TIMEOUT_SECONDS)
    async with async_session_factory() as db:
        result = await db.execute(
            update(AsyncTask)
            .where(
                AsyncTask.status == AsyncTaskStatus.RUNNING,
                AsyncTask.locked_at < cutoff,
            )
            .values(
                status=AsyncTaskStatus.PENDING,
                locked_at=None,
                locked_by=None,
            )
            .returning(AsyncTask.id)
        )
        released = result.all()
        if released:
            await db.commit()
            logger.warning("释放 %d 个超时任务锁: %s", len(released), [str(r[0]) for r in released])


async def _poll_and_execute_one() -> bool:
    """尝试领取并执行一个任务。返回 True 表示成功领取。

    使用两个 session：
    1. 领取 session — SELECT FOR UPDATE SKIP LOCKED + 标记 running，快速释放行锁
    2. 执行 session — handler 执行 + 状态更新，在同一事务中完成

    领取时将关键字段提取为局部变量，避免脱管 ORM 对象问题。
    """
    now = datetime.now(timezone.utc)
    worker_id = _get_worker_id()

    # ── 阶段 1：原子领取 ──
    task_id: UUID | None = None
    task_type: str = ""
    task_payload: dict[str, Any] = {}
    task_retry_count: int = 0
    task_max_retries: int = 3

    async with async_session_factory() as db:
        result = await db.execute(
            select(AsyncTask)
            .where(
                AsyncTask.status == AsyncTaskStatus.PENDING,
                AsyncTask.run_after <= now,
            )
            .order_by(AsyncTask.priority.desc(), AsyncTask.created_at.asc())
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        task: AsyncTask | None = result.scalar_one_or_none()
        if not task:
            return False

        # 提取值到局部变量，之后不再访问脱管对象
        task_id = task.id
        task_type = task.task_type
        task_payload = task.payload
        task_retry_count = task.retry_count
        task_max_retries = task.max_retries

        task.status = AsyncTaskStatus.RUNNING
        task.locked_at = now
        task.locked_by = worker_id
        if not task.started_at:
            task.started_at = now
        await db.commit()

    # ── 阶段 2：执行 handler + 更新状态（同一 session） ──
    handler = _handlers.get(task_type)
    if not handler:
        logger.error("未注册的任务类型: %s (task_id=%s)", task_type, task_id)
        async with async_session_factory() as db:
            await db.execute(
                update(AsyncTask).where(AsyncTask.id == task_id).values(
                    status=AsyncTaskStatus.FAILED,
                    error=f"未注册的任务类型: {task_type}",
                    completed_at=datetime.now(timezone.utc),
                )
            )
            await db.commit()
        return True

    try:
        async with async_session_factory() as db:
            result_data = await handler(db, task_payload)
            # handler 执行成功，在同一 session 中更新状态
            await db.execute(
                update(AsyncTask).where(AsyncTask.id == task_id).values(
                    status=AsyncTaskStatus.COMPLETED,
                    result=result_data or {},
                    error=None,
                    locked_at=None,
                    locked_by=None,
                    completed_at=datetime.now(timezone.utc),
                )
            )
            await db.commit()
        logger.info("任务执行成功: id=%s, type=%s", task_id, task_type)

    except Exception as exc:
        error_text = _truncate_error(f"{exc}\n\n{traceback.format_exc()}")
        logger.error("任务执行失败: id=%s, type=%s, error=%s", task_id, task_type, exc)

        new_retry_count = task_retry_count + 1
        if new_retry_count >= task_max_retries:
            async with async_session_factory() as db:
                await db.execute(
                    update(AsyncTask).where(AsyncTask.id == task_id).values(
                        status=AsyncTaskStatus.FAILED,
                        retry_count=new_retry_count,
                        error=error_text,
                        locked_at=None,
                        locked_by=None,
                        completed_at=datetime.now(timezone.utc),
                    )
                )
                await db.commit()
            logger.warning("任务彻底失败（已达最大重试 %d 次）: id=%s", task_max_retries, task_id)
        else:
            # 指数退避：第 1 次重试等 30s，第 2 次 60s，第 3 次 120s...
            delay = RETRY_BASE_DELAY_SECONDS * (2 ** task_retry_count)
            run_after = datetime.now(timezone.utc) + timedelta(seconds=delay)
            async with async_session_factory() as db:
                await db.execute(
                    update(AsyncTask).where(AsyncTask.id == task_id).values(
                        status=AsyncTaskStatus.PENDING,
                        retry_count=new_retry_count,
                        error=error_text,
                        run_after=run_after,
                        locked_at=None,
                        locked_by=None,
                    )
                )
                await db.commit()
            logger.info(
                "任务将重试: id=%s, retry=%d/%d, delay=%ds",
                task_id, new_retry_count, task_max_retries, delay,
            )

    return True


# ── Worker 主循环 ─────────────────────────────────────────────

_worker_task: asyncio.Task[None] | None = None


async def _worker_loop() -> None:
    """Worker 主循环：持续轮询并执行任务，空闲时指数退避。"""
    logger.info("TaskQueue Worker 已启动 (worker_id=%s)", _get_worker_id())

    stale_check_counter: int = 0
    current_interval: float = POLL_INTERVAL_SECONDS

    while True:
        try:
            stale_check_counter += 1
            if stale_check_counter >= 30:
                stale_check_counter = 0
                await _release_stale_locks()

            got_task = await _poll_and_execute_one()

            if got_task:
                # 有任务时重置间隔，立即继续
                current_interval = POLL_INTERVAL_SECONDS
            else:
                # 空闲时逐步增加间隔，最大 30s
                await asyncio.sleep(current_interval)
                current_interval = min(current_interval * 1.5, MAX_POLL_INTERVAL_SECONDS)

        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.error("Worker 轮询异常: %s", exc)
            await asyncio.sleep(POLL_INTERVAL_SECONDS * 2)

    logger.info("TaskQueue Worker 已停止")


def start_worker() -> None:
    """启动 Worker 后台协程（在 FastAPI lifespan 中调用）。"""
    global _worker_task
    if _worker_task and not _worker_task.done():
        logger.warning("Worker 已在运行中，跳过重复启动")
        return
    _worker_task = asyncio.create_task(_worker_loop())


async def stop_worker() -> None:
    """优雅停止 Worker（在 FastAPI shutdown 中调用）。"""
    global _worker_task
    if _worker_task and not _worker_task.done():
        _worker_task.cancel()
        try:
            await _worker_task
        except asyncio.CancelledError:
            pass
    _worker_task = None
    logger.info("TaskQueue Worker 已关闭")
