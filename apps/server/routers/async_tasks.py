"""异步任务管理路由 — 查看任务状态、手动重试、取消。

仅管理员可操作，用于后台监控和运维。
"""

from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.middleware.errors import NotFoundError
from apps.server.middleware.rbac import require_role
from apps.server.models.enums import UserRole
from apps.server.models.user import User
from apps.server.schemas.async_task import AsyncTaskResponse
from apps.server.schemas.common import PaginatedResponse
from apps.server.services.task_queue import TaskQueueService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/async-tasks", tags=["async-tasks"])


# ── 列表查询 ──────────────────────────────────────────────────


@router.get("")
async def list_tasks(
    status: str | None = None,
    task_type: str | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> PaginatedResponse[AsyncTaskResponse]:
    """任务列表（支持状态和类型过滤）"""
    items, total = await TaskQueueService.list_tasks(
        db, status=status, task_type=task_type, offset=offset, limit=limit,
    )
    return PaginatedResponse(
        items=[AsyncTaskResponse.model_validate(t) for t in items],
        total=total,
    )


# ── 详情 ──────────────────────────────────────────────────────


@router.get("/{task_id}")
async def get_task(
    task_id: UUID,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> AsyncTaskResponse:
    """任务详情"""
    task = await TaskQueueService.get_task(db, task_id)
    if not task:
        raise NotFoundError("任务不存在")
    return AsyncTaskResponse.model_validate(task)


# ── 手动重试 ──────────────────────────────────────────────────


@router.post("/{task_id}/retry")
async def retry_task(
    task_id: UUID,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> AsyncTaskResponse:
    """手动重试失败/已取消的任务"""
    task = await TaskQueueService.retry_task(db, task_id)
    return AsyncTaskResponse.model_validate(task)


# ── 取消 ──────────────────────────────────────────────────────


@router.post("/{task_id}/cancel")
async def cancel_task(
    task_id: UUID,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> AsyncTaskResponse:
    """取消待执行/失败的任务"""
    task = await TaskQueueService.cancel_task(db, task_id)
    return AsyncTaskResponse.model_validate(task)
