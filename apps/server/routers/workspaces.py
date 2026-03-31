"""Workspace CRUD routes + 成员管理接口。"""

from __future__ import annotations

import logging
from uuid import UUID

logger = logging.getLogger(__name__)

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.middleware.rbac import require_permission
from apps.server.models.user import User
from apps.server.models.project import Workspace, WorkspaceMember
from apps.server.models.enums import UserRole
from apps.server.services.project_service import WorkspaceService
from apps.server.schemas.workspace import (
    WorkspaceCreate, WorkspaceUpdate, WorkspaceResponse, WorkspaceListResponse,
    WorkspaceMemberResponse, WorkspaceMemberListResponse, AddMemberRequest,
)
from apps.server.schemas.common import MessageResponse
from apps.server.dependencies.project_access import require_workspace_access, require_workspace_owner_or_admin

router = APIRouter(prefix="/api/workspaces", tags=["workspaces"])


def _to_workspace_response(ws: Workspace) -> WorkspaceResponse:
    return WorkspaceResponse(
        id=str(ws.id),
        name=ws.name,
        description=ws.description,
        owner_id=str(ws.owner_id),
        member_count=len(ws.__dict__["members"]) if "members" in ws.__dict__ else None,
        created_at=ws.created_at.isoformat() if ws.created_at else None,
        updated_at=ws.updated_at.isoformat() if ws.updated_at else None,
    )


def _to_member_response(wm: WorkspaceMember) -> WorkspaceMemberResponse:
    return WorkspaceMemberResponse(
        user_id=str(wm.user_id),
        username=wm.user.username if wm.user else "",
        display_name=wm.user.display_name if wm.user else None,
        role=wm.role,
        joined_at=wm.created_at.isoformat() if wm.created_at else None,
    )


@router.get("")
async def list_workspaces(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceListResponse:
    """列出当前用户可见的工作空间（自己是成员的，或 admin 查全部）。"""
    items, total = await WorkspaceService.list_workspaces(db, current_user, offset, limit)
    return WorkspaceListResponse(
        items=[_to_workspace_response(w) for w in items],
        total=total,
    )


@router.post("")
async def create_workspace(
    body: WorkspaceCreate,
    # 仅 GROUP_LEADER / ADMIN / SUPER_ADMIN 可创建工作空间
    current_user: User = Depends(require_permission("workspace:write")),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceResponse:
    """创建工作空间。需要 workspace:write 权限（组长、管理员）。"""
    # 额外校验：普通 developer/user 没有 workspace:write 权限，已在 require_permission 拦截
    # GROUP_LEADER 角色才被赋予 workspace:write，见 rbac.py
    ws = await WorkspaceService.create_workspace(db, current_user, body.name, body.description)
    logger.info("创建工作空间: name=%s, owner=%s", body.name, current_user.username)
    return _to_workspace_response(ws)


@router.get("/{workspace_id}")
async def get_workspace(
    workspace_id: UUID,
    # 成员或 admin 可查看工作空间详情
    _user: User = Depends(require_workspace_access()),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceResponse:
    ws = await WorkspaceService.get_workspace(db, workspace_id)
    return _to_workspace_response(ws)


@router.patch("/{workspace_id}")
async def update_workspace(
    workspace_id: UUID,
    body: WorkspaceUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceResponse:
    """更新工作空间（仅 owner 或 admin）。"""
    ws = await WorkspaceService.update_workspace(
        db, workspace_id, current_user,
        name=body.name, description=body.description,
    )
    return _to_workspace_response(ws)


@router.delete("/{workspace_id}")
async def delete_workspace(
    workspace_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """删除工作空间（仅 owner 或 admin，级联删除所有项目）。"""
    await WorkspaceService.delete_workspace(db, workspace_id, current_user)
    logger.info("删除工作空间: workspace_id=%s, by user=%s", workspace_id, current_user.username)
    return MessageResponse(detail="已删除")


# ── 成员管理接口 ───────────────────────────────────────────────


@router.get("/{workspace_id}/members")
async def list_members(
    workspace_id: UUID,
    # 成员或 admin 可查看成员列表
    _user: User = Depends(require_workspace_access()),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceMemberListResponse:
    """获取工作空间成员列表。"""
    members = await WorkspaceService.list_members(db, workspace_id)
    return WorkspaceMemberListResponse(
        items=[_to_member_response(m) for m in members],
        total=len(members),
    )


@router.post("/{workspace_id}/members")
async def add_member(
    workspace_id: UUID,
    body: AddMemberRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> WorkspaceMemberResponse:
    """添加成员到工作空间（仅 workspace owner 或 admin）。"""
    member = await WorkspaceService.add_member(
        db, workspace_id, UUID(body.user_id), current_user
    )
    # 重新 SELECT 以加载 user 关系，避免在新 INSERT 对象上触发懒加载
    result = await db.execute(
        select(WorkspaceMember)
        .options(selectinload(WorkspaceMember.user))
        .where(WorkspaceMember.id == member.id)
    )
    loaded = result.scalar_one()
    logger.info("添加工作空间成员: workspace_id=%s, user_id=%s, by user=%s", workspace_id, body.user_id, current_user.username)
    return _to_member_response(loaded)


@router.delete("/{workspace_id}/members/{user_id}")
async def remove_member(
    workspace_id: UUID,
    user_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """移除工作空间成员（仅 workspace owner 或 admin；owner 自身不可移除）。"""
    await WorkspaceService.remove_member(db, workspace_id, user_id, current_user)
    logger.info("移除工作空间成员: workspace_id=%s, user_id=%s, by user=%s", workspace_id, user_id, current_user.username)
    return MessageResponse(detail="已移除成员")
