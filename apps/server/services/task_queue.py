"""异步任务队列服务 — 基于数据库的可靠任务调度。

核心机制：
- 入队：写入 async_tasks 表（pending 状态），立即返回，并发 NOTIFY 唤醒 Worker
- 领取：SELECT ... FOR UPDATE SKIP LOCKED 原子领取，多 Worker 安全
- 执行：调用注册的 handler 函数，捕获异常；支持并发执行（信号量控制）
- 重试：失败后指数退避（30s * 2^retry_count），超过 max_retries 标记 failed
- 超时：locked_at 超过 LOCK_TIMEOUT_SECONDS 自动释放回 pending（递增 retry_count）
- Worker：后台协程轮询 + LISTEN/NOTIFY 即时唤醒，服务启动时自动拉起
- 关闭：优雅等待正在执行的任务完成，超时后强制取消
"""

from __future__ import annotations

import asyncio
import logging
import os
import traceback
from collections.abc import Awaitable, Callable
from datetime import datetime, timedelta, timezone
from typing import Any, NamedTuple
from uuid import UUID

from sqlalchemy import func, select, text, update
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
MAX_CONCURRENT_TASKS: int = 5               # 最大并发任务数
GRACEFUL_SHUTDOWN_TIMEOUT: int = 30         # 优雅关闭等待秒数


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
        入队后发 NOTIFY 通知 Worker 立即领取。
        """
        task = AsyncTask(
            task_type=task_type,
            payload=payload,
            priority=priority,
            max_retries=max_retries,
        )
        db.add(task)
        await db.flush()
        # 通知 Worker 有新任务（随事务一起 commit 时生效）
        await db.execute(text("NOTIFY task_notify"))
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
        await db.execute(text("NOTIFY task_notify"))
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


class ClaimedTask(NamedTuple):
    """领取到的任务元数据，脱离 ORM 对象使用。"""

    task_id: UUID
    task_type: str
    payload: dict[str, Any]
    retry_count: int
    max_retries: int


def _truncate_error(error_text: str) -> str:
    """截断错误信息，防止存储过大。"""
    if len(error_text) <= MAX_ERROR_LENGTH:
        return error_text
    return "...(truncated)\n" + error_text[-MAX_ERROR_LENGTH:]


async def _release_stale_locks() -> None:
    """释放超时的任务锁 — running 状态但 locked_at 超过阈值。

    递增 retry_count，超过 max_retries 标记 failed，防止无限重试。
    """
    cutoff = datetime.now(timezone.utc) - timedelta(seconds=LOCK_TIMEOUT_SECONDS)
    async with async_session_factory() as db:
        result = await db.execute(
            select(AsyncTask)
            .where(
                AsyncTask.status == AsyncTaskStatus.RUNNING,
                AsyncTask.locked_at < cutoff,
            )
            .with_for_update()
        )
        tasks = list(result.scalars().all())
        if not tasks:
            return

        now = datetime.now(timezone.utc)
        for t in tasks:
            t.retry_count += 1
            t.locked_at = None
            t.locked_by = None
            if t.retry_count >= t.max_retries:
                # 超过最大重试次数，标记失败
                t.status = AsyncTaskStatus.FAILED
                t.error = f"任务执行超时（已达最大重试 {t.max_retries} 次）"
                t.completed_at = now
                logger.warning(
                    "超时任务已标记失败: id=%s, retry=%d/%d",
                    t.id, t.retry_count, t.max_retries,
                )
            else:
                # 指数退避后重新入队
                t.status = AsyncTaskStatus.PENDING
                delay = RETRY_BASE_DELAY_SECONDS * (2 ** (t.retry_count - 1))
                t.run_after = now + timedelta(seconds=delay)
                logger.warning(
                    "释放超时任务: id=%s, retry=%d/%d, delay=%ds",
                    t.id, t.retry_count, t.max_retries, delay,
                )

        await db.commit()
        logger.warning("释放 %d 个超时任务锁", len(tasks))


async def _claim_one() -> ClaimedTask | None:
    """尝试原子领取一个 pending 任务。

    使用 SELECT FOR UPDATE SKIP LOCKED 保证多 Worker 安全。
    领取后提取关键字段到 ClaimedTask，避免脱管 ORM 对象问题。
    """
    now = datetime.now(timezone.utc)
    worker_id = _get_worker_id()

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
            return None

        claimed = ClaimedTask(
            task_id=task.id,
            task_type=task.task_type,
            payload=task.payload,
            retry_count=task.retry_count,
            max_retries=task.max_retries,
        )

        task.status = AsyncTaskStatus.RUNNING
        task.locked_at = now
        task.locked_by = worker_id
        if not task.started_at:
            task.started_at = now
        await db.commit()

    return claimed


async def _mark_failed_or_retry(
    task_id: UUID,
    error_text: str,
    retry_count: int,
    max_retries: int,
) -> None:
    """标记任务失败或安排重试 — 统一处理失败/超时后的状态更新。"""
    new_retry_count = retry_count + 1
    if new_retry_count >= max_retries:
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
        logger.warning(
            "任务彻底失败（已达最大重试 %d 次）: id=%s", max_retries, task_id,
        )
    else:
        delay = RETRY_BASE_DELAY_SECONDS * (2 ** retry_count)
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
            task_id, new_retry_count, max_retries, delay,
        )


async def _execute_one(claimed: ClaimedTask) -> None:
    """执行已领取的任务 — handler 和状态更新使用独立 session。

    handler 使用独立 session 处理业务逻辑并 commit；
    状态更新使用另一个独立 session，即使状态更新失败，
    超时释放机制会兜底（对于幂等 handler 是安全的）。
    """
    task_id = claimed.task_id
    task_type = claimed.task_type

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
        return

    start_time = datetime.now(timezone.utc)
    try:
        # handler 使用独立 session 处理业务
        async with async_session_factory() as handler_db:
            result_data = await handler(handler_db, claimed.payload)
            await handler_db.commit()

        elapsed = (datetime.now(timezone.utc) - start_time).total_seconds()

        async with async_session_factory() as status_db:
            await status_db.execute(
                update(AsyncTask).where(AsyncTask.id == task_id).values(
                    status=AsyncTaskStatus.COMPLETED,
                    result=result_data or {},
                    error=None,
                    locked_at=None,
                    locked_by=None,
                    completed_at=datetime.now(timezone.utc),
                )
            )
            await status_db.commit()
        logger.info(
            "任务执行成功: id=%s, type=%s, elapsed=%.1fs",
            task_id, task_type, elapsed,
        )

    except Exception as exc:
        elapsed = (datetime.now(timezone.utc) - start_time).total_seconds()
        error_text = _truncate_error(f"{exc}\n\n{traceback.format_exc()}")
        logger.error(
            "任务执行失败: id=%s, type=%s, elapsed=%.1fs, error=%s",
            task_id, task_type, elapsed, exc,
        )

        await _mark_failed_or_retry(
            task_id, error_text, claimed.retry_count, claimed.max_retries,
        )


# ── Worker 主循环 ─────────────────────────────────────────────

_shutdown_event: asyncio.Event | None = None
_notify_event: asyncio.Event | None = None
_worker_task: asyncio.Task[None] | None = None
_listener_task: asyncio.Task[None] | None = None


async def _listen_loop() -> None:
    """监听 PostgreSQL task_notify 通道，收到通知时唤醒 Worker。

    使用原生 asyncpg 连接（非 SQLAlchemy），保持长连接监听。
    断线后自动重连。
    """
    import asyncpg

    from apps.server.config import settings

    assert _shutdown_event is not None
    assert _notify_event is not None

    # 将 SQLAlchemy 的 async URL 转为 asyncpg 格式
    dsn = settings.database_url.replace("postgresql+asyncpg://", "postgresql://")

    def _on_notify(conn: asyncpg.Connection, pid: int, channel: str, payload: str) -> None:
        _notify_event.set()

    while not _shutdown_event.is_set():
        conn: asyncpg.Connection | None = None
        try:
            conn = await asyncpg.connect(dsn)
            await conn.add_listener("task_notify", _on_notify)
            logger.info("LISTEN task_notify 已连接")

            # 保持连接直到关闭信号
            while not _shutdown_event.is_set():
                try:
                    await asyncio.wait_for(_shutdown_event.wait(), timeout=60)
                    break  # 收到关闭信号
                except asyncio.TimeoutError:
                    # 定期心跳保活
                    await conn.execute("SELECT 1")

        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.warning("LISTEN 连接异常: %s, 5s 后重连", e)
            if not _shutdown_event.is_set():
                await asyncio.sleep(5)
        finally:
            if conn:
                try:
                    await conn.close()
                except Exception:
                    pass

    logger.info("LISTEN task_notify 已停止")


async def _execute_with_sem(
    sem: asyncio.Semaphore,
    claimed: ClaimedTask,
) -> None:
    """在信号量保护下执行任务，完成后释放信号量。"""
    try:
        await _execute_one(claimed)
    finally:
        sem.release()


async def _worker_loop() -> None:
    """Worker 主循环：并发领取并执行任务，支持 NOTIFY 唤醒和空闲退避。"""
    assert _shutdown_event is not None
    assert _notify_event is not None

    logger.info("TaskQueue Worker 已启动 (worker_id=%s)", _get_worker_id())

    sem = asyncio.Semaphore(MAX_CONCURRENT_TASKS)
    running_tasks: set[asyncio.Task[None]] = set()
    last_stale_check = datetime.now(timezone.utc)
    current_interval: float = POLL_INTERVAL_SECONDS

    while not _shutdown_event.is_set():
        # 清理已完成的 task 引用
        running_tasks = {t for t in running_tasks if not t.done()}

        try:
            # 定期检查超时锁（基于时间而非计数，不受退避影响）
            now = datetime.now(timezone.utc)
            if (now - last_stale_check).total_seconds() >= 60:
                last_stale_check = now
                await _release_stale_locks()

            # 等待空闲槽位（阻塞直到有槽位释放）
            await sem.acquire()

            # 尝试领取任务
            claimed = await _claim_one()
            if claimed:
                # 领取成功，启动并发执行（信号量在 _execute_with_sem 中释放）
                task = asyncio.create_task(_execute_with_sem(sem, claimed))
                running_tasks.add(task)
                current_interval = POLL_INTERVAL_SECONDS
            else:
                # 没有可执行的任务，归还信号量
                sem.release()
                # 等待 NOTIFY 唤醒或超时
                _notify_event.clear()
                try:
                    await asyncio.wait_for(
                        _wait_any(_shutdown_event, _notify_event),
                        timeout=current_interval,
                    )
                    if _shutdown_event.is_set():
                        break
                    # 收到 NOTIFY，重置间隔
                    _notify_event.clear()
                    current_interval = POLL_INTERVAL_SECONDS
                except asyncio.TimeoutError:
                    # 正常超时，增加间隔
                    current_interval = min(
                        current_interval * 1.5, MAX_POLL_INTERVAL_SECONDS,
                    )

        except asyncio.CancelledError:
            break
        except Exception as exc:
            logger.error("Worker 轮询异常: %s", exc)
            if not _shutdown_event.is_set():
                await asyncio.sleep(POLL_INTERVAL_SECONDS * 2)

    # ── 优雅关闭：等待正在执行的任务完成 ──
    running_tasks = {t for t in running_tasks if not t.done()}
    if running_tasks:
        logger.info("等待 %d 个正在执行的任务完成...", len(running_tasks))
        done, pending = await asyncio.wait(
            running_tasks, timeout=GRACEFUL_SHUTDOWN_TIMEOUT,
        )
        if pending:
            logger.warning("强制取消 %d 个未完成任务", len(pending))
            for t in pending:
                t.cancel()
            await asyncio.gather(*pending, return_exceptions=True)

    logger.info("TaskQueue Worker 已停止")


async def _wait_any(*events: asyncio.Event) -> None:
    """等待任意一个 Event 被 set。"""
    tasks = [asyncio.create_task(e.wait()) for e in events]
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for t in tasks:
            if not t.done():
                t.cancel()


# ── 启动/停止 ────────────────────────────────────────────────


def start_worker() -> None:
    """启动 Worker 后台协程 + LISTEN 监听（在 FastAPI lifespan 中调用）。"""
    global _worker_task, _listener_task, _shutdown_event, _notify_event

    if _worker_task and not _worker_task.done():
        logger.warning("Worker 已在运行中，跳过重复启动")
        return

    _shutdown_event = asyncio.Event()
    _notify_event = asyncio.Event()
    _worker_task = asyncio.create_task(_worker_loop())
    _listener_task = asyncio.create_task(_listen_loop())


async def stop_worker() -> None:
    """优雅停止 Worker 和 LISTEN 监听（在 FastAPI shutdown 中调用）。"""
    global _worker_task, _listener_task

    if _shutdown_event:
        _shutdown_event.set()  # 通知所有协程停止

    # 等待 Worker 完成（含优雅关闭等待）
    if _worker_task and not _worker_task.done():
        try:
            await asyncio.wait_for(
                _worker_task, timeout=GRACEFUL_SHUTDOWN_TIMEOUT + 5,
            )
        except asyncio.TimeoutError:
            logger.warning("Worker 关闭超时，强制取消")
            _worker_task.cancel()
            try:
                await _worker_task
            except asyncio.CancelledError:
                pass

    # 停止 LISTEN
    if _listener_task and not _listener_task.done():
        _listener_task.cancel()
        try:
            await _listener_task
        except asyncio.CancelledError:
            pass

    _worker_task = None
    _listener_task = None
    logger.info("TaskQueue Worker 已关闭")
