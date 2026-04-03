"""异步任务 ORM 模型 — 持久化后台任务队列。

服务重启不丢失任务，失败自动重试，支持执行日志和后台管理。
"""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, UUIDMixin, TimestampMixin
from .enums import AsyncTaskStatus


class AsyncTask(UUIDMixin, TimestampMixin, Base):
    """异步任务记录 — 由 Worker 轮询执行。"""
    __tablename__ = "async_tasks"

    # ── 任务定义 ──
    task_type: Mapped[str] = mapped_column(
        String(64), nullable=False,
    )  # 任务类型标识，对应 handler 注册表
    payload: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict,
    )  # 任务参数（JSON）

    # ── 执行状态 ──
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default=AsyncTaskStatus.PENDING,
    )
    priority: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0,
    )  # 优先级，越大越优先
    retry_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0,
    )  # 已重试次数
    max_retries: Mapped[int] = mapped_column(
        Integer, nullable=False, default=3,
    )  # 最大重试次数
    run_after: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False,
        server_default="now()",
    )  # 最早可执行时间（用于延迟重试）

    # ── Worker 锁 ──
    locked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )
    locked_by: Mapped[str | None] = mapped_column(
        String(64), nullable=True,
    )  # Worker 实例标识

    # ── 执行结果 ──
    result: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB, nullable=True,
    )  # 执行结果或结构化信息
    error: Mapped[str | None] = mapped_column(
        Text, nullable=True,
    )  # 最近一次错误详情（含 traceback）

    # ── 时间节点 ──
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )  # 首次开始执行时间
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )  # 完成时间
