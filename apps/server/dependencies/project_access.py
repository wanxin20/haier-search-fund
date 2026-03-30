"""项目访问权限依赖 — 统一校验用户是否有权限访问某个项目或工作空间。

设计原则：
- admin / super_admin 拥有全部资源的访问权限
- 其他角色只能访问自己所在工作空间下的资源
- 校验链路：project → workspace_members 表（单次 JOIN 查询）
- 所有项目下的子资源（文件、知识库、记忆、工作流等）统一通过此模块控制
"""

from __future__ import annotations

import logging
from uuid import UUID

logger = logging.getLogger(__name__)

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.middleware.errors import ForbiddenError, NotFoundError
from apps.server.models.enums import UserRole, WorkspaceMemberRole
from apps.server.models.project import Project, WorkspaceMember
from apps.server.models.user import User


# ── 内部辅助（供本模块和 project_service 共用）────────────────


def _is_admin(user: User) -> bool:
    return user.role in (UserRole.ADMIN, UserRole.SUPER_ADMIN)


async def _is_workspace_member(
    db: AsyncSession, workspace_id: UUID, user_id: UUID
) -> bool:
    """检查用户是否为指定工作空间的成员（owner 或 member）。"""
    result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
        )
    )
    return result.scalar_one_or_none() is not None


async def _is_workspace_owner(
    db: AsyncSession, workspace_id: UUID, user_id: UUID
) -> bool:
    """检查用户是否为指定工作空间的 owner。"""
    result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
            WorkspaceMember.role == WorkspaceMemberRole.OWNER,
        )
    )
    return result.scalar_one_or_none() is not None


async def _get_workspace_member(
    db: AsyncSession, workspace_id: UUID, user_id: UUID
) -> WorkspaceMember | None:
    """查询用户在工作空间中的成员记录（含 role 信息）。"""
    result = await db.execute(
        select(WorkspaceMember).where(
            WorkspaceMember.workspace_id == workspace_id,
            WorkspaceMember.user_id == user_id,
        )
    )
    return result.scalar_one_or_none()


# ── 公共校验函数（用于 body/query 参数场景的直接调用）─────────


async def check_project_access(db: AsyncSession, project_id: UUID, user: User) -> None:
    """校验用户是否有权访问指定项目（非 FastAPI 依赖版本）。

    用单次 JOIN 查询同时确认项目存在 + 用户是否为工作空间成员。
    admin/super_admin 直接放行。
    """
    if _is_admin(user):
        return
    # 单次 JOIN：确认项目存在且用户是其工作空间成员
    result = await db.execute(
        select(Project).where(Project.id == project_id)
    )
    project = result.scalar_one_or_none()
    if not project:
        raise NotFoundError("项目不存在")
    if not await _is_workspace_member(db, project.workspace_id, user.id):
        logger.warning("越权访问被拒绝: user=%s(id=%s), project_id=%s, workspace_id=%s", user.username, user.id, project_id, project.workspace_id)
        raise ForbiddenError(
            code="NOT_WORKSPACE_MEMBER",
            message="您不是该项目所属工作空间的成员",
        )


# ── FastAPI 依赖工厂 ──────────────────────────────────────────


def require_project_access():
    """FastAPI 依赖：校验当前用户是否有权限访问 project_id 路径参数对应的项目。"""
    async def _dep(
        project_id: UUID,
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        await check_project_access(db, project_id, current_user)
        return current_user

    return _dep


def require_workspace_access():
    """FastAPI 依赖：校验当前用户是否有权限访问 workspace_id 路径参数对应的工作空间。"""
    async def _dep(
        workspace_id: UUID,
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        if _is_admin(current_user):
            return current_user
        if not await _is_workspace_member(db, workspace_id, current_user.id):
            raise ForbiddenError(
                code="NOT_WORKSPACE_MEMBER",
                message="您不是该工作空间的成员",
            )
        return current_user

    return _dep


def require_workspace_owner_or_admin():
    """FastAPI 依赖：校验当前用户是否为 workspace_id 路径参数对应工作空间的 owner 或 admin。"""
    async def _dep(
        workspace_id: UUID,
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        if _is_admin(current_user):
            return current_user
        if not await _is_workspace_owner(db, workspace_id, current_user.id):
            raise ForbiddenError(
                code="NOT_WORKSPACE_OWNER",
                message="仅工作空间创建者（组长）或管理员可执行此操作",
            )
        return current_user

    return _dep
