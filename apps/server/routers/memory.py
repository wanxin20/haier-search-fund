"""Memory routes: sync, pull, list, update, delete.

路径风格与 03-服务端接口与数据库.md 保持一致。
所有涉及 project_id 的接口均校验用户是否为该项目所属工作空间的成员。
"""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.middleware.errors import ForbiddenError
from apps.server.models.user import User
from apps.server.models.memory import Memory
from apps.server.models.enums import UserRole
from apps.server.schemas.memory import (
    MemorySyncRequest, MemoryPullRequest,
    MemoryResponse, MemoryListResponse,
)
from apps.server.schemas.common import MessageResponse
from apps.server.services.memory_service import MemoryService
from apps.server.dependencies.project_access import check_project_access, require_project_access

router = APIRouter(prefix="/api/memory", tags=["memory"])


def _to_memory_response(m: Memory) -> MemoryResponse:
    return MemoryResponse(
        id=str(m.id), project_id=str(m.project_id), user_id=str(m.user_id),
        category=m.category, key=m.key, content=m.content,
        version=m.version,
        updated_at=m.updated_at.isoformat() if m.updated_at else None,
    )


@router.post("/sync")
async def sync_memory(
    body: MemorySyncRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MemoryResponse:
    """客户端推送记忆（幂等）。需为该项目所属工作空间的成员。"""
    await check_project_access(db, UUID(body.project_id), current_user)
    m = await MemoryService.push(
        db, UUID(body.project_id), current_user.id, body.key, body.content, body.category, body.metadata
    )
    return _to_memory_response(m)


@router.get("/{project_id}")
async def list_memories(
    project_id: UUID,
    category: str | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    # project_id 是路径参数，直接使用依赖
    _user: User = Depends(require_project_access()),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MemoryListResponse:
    """拉取项目长期记忆。管理员可查看项目下所有记忆，普通用户只查看自己的。"""
    # 管理员查看全部记忆，普通用户按 user_id 过滤
    uid = None if current_user.role in (UserRole.ADMIN, UserRole.SUPER_ADMIN) else current_user.id
    items, total = await MemoryService.list_memories(
        db, project_id, uid, category, offset, limit
    )
    return MemoryListResponse(items=[_to_memory_response(m) for m in items], total=total)


@router.post("/pull")
async def pull(
    body: MemoryPullRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MemoryResponse:
    """拉取单条记忆（需为该项目所属工作空间的成员）。"""
    await check_project_access(db, UUID(body.project_id), current_user)
    m = await MemoryService.pull(db, UUID(body.project_id), current_user.id, body.key)
    return _to_memory_response(m)


@router.put("/{memory_id}")
async def update_memory(
    memory_id: UUID,
    body: MemorySyncRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MemoryResponse:
    """手动修正记忆（需为该项目所属工作空间的成员）。"""
    await check_project_access(db, UUID(body.project_id), current_user)
    m = await MemoryService.push(
        db, UUID(body.project_id), current_user.id, body.key, body.content, body.category, body.metadata
    )
    return _to_memory_response(m)


@router.delete("/{memory_id}")
async def delete_memory(
    memory_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """删除记忆（记忆所有者或 admin 可删除）。"""
    mem = await MemoryService.get_by_id(db, memory_id)
    if mem.user_id != current_user.id and current_user.role not in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
        raise ForbiddenError(code="NOT_RESOURCE_OWNER", message="非记忆所有者")
    await MemoryService.delete(db, memory_id)
    return MessageResponse(detail="已删除")
