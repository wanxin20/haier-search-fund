"""Workspace, Project and Conversation CRUD service."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.errors import AppError, NotFoundError, ForbiddenError, BusinessError, ConflictError
from apps.server.models.project import Conversation, Project, Workspace, WorkspaceMember
from apps.server.models.user import User
from apps.server.models.enums import ProjectStage, UserRole, UserStatus, WorkspaceMemberRole
from apps.server.schemas.project import ProjectSettings
from apps.server.dependencies.project_access import (
    _is_admin, _is_workspace_member, _is_workspace_owner, _get_workspace_member,
)


# 合法的阶段转换路径（与 project_stages.json x-allowed-transitions 一致）
ALLOWED_TRANSITIONS: dict[str, list[str]] = {
    ProjectStage.RESEARCH: [ProjectStage.SCREENING],
    ProjectStage.SCREENING: [ProjectStage.DUE_DILIGENCE, ProjectStage.RESEARCH],
    ProjectStage.DUE_DILIGENCE: [ProjectStage.INVESTMENT_REVIEW, ProjectStage.SCREENING],
    ProjectStage.INVESTMENT_REVIEW: [ProjectStage.SIGNING, ProjectStage.DUE_DILIGENCE],
    ProjectStage.SIGNING: [ProjectStage.POST_INVESTMENT, ProjectStage.INVESTMENT_REVIEW],
    ProjectStage.POST_INVESTMENT: [],  # 终态
}


# ── Workspaces ────────────────────────────────────────────────

class WorkspaceService:
    @staticmethod
    async def list_workspaces(
        db: AsyncSession, current_user: User, offset: int = 0, limit: int = 50
    ) -> tuple[list[Workspace], int]:
        """列出当前用户可见的工作空间。

        admin/super_admin 查看全部；其他用户查看自己是成员（owner 或 member）的工作空间。
        """
        if _is_admin(current_user):
            q = select(Workspace)
            count_q = select(func.count()).select_from(Workspace)
        else:
            # 通过 workspace_members 关联过滤，确保只返回用户所在的工作空间
            member_ws_ids = (
                select(WorkspaceMember.workspace_id)
                .where(WorkspaceMember.user_id == current_user.id)
                .scalar_subquery()
            )
            q = select(Workspace).where(Workspace.id.in_(member_ws_ids))
            count_q = (
                select(func.count())
                .select_from(Workspace)
                .where(Workspace.id.in_(member_ws_ids))
            )
        total = (await db.execute(count_q)).scalar() or 0
        result = await db.execute(q.offset(offset).limit(limit).order_by(Workspace.created_at.desc()))
        return list(result.scalars().all()), total

    @staticmethod
    async def create_workspace(
        db: AsyncSession, owner: User, name: str, description: str | None = None
    ) -> Workspace:
        """创建工作空间，仅 GROUP_LEADER / ADMIN / SUPER_ADMIN 可调用。

        创建后自动将 owner 写入 workspace_members 表（role=owner）。
        路由层应先校验角色权限，此处不重复校验。
        """
        ws = Workspace(name=name, description=description, owner_id=owner.id)
        db.add(ws)
        await db.flush()  # 获取 ws.id

        # 将创建者自动加入成员表，role=owner
        member = WorkspaceMember(
            workspace_id=ws.id,
            user_id=owner.id,
            role=WorkspaceMemberRole.OWNER,
        )
        db.add(member)
        await db.flush()
        return ws

    @staticmethod
    async def get_workspace(db: AsyncSession, workspace_id: UUID) -> Workspace:
        result = await db.execute(select(Workspace).where(Workspace.id == workspace_id))
        ws = result.scalar_one_or_none()
        if not ws:
            raise NotFoundError("工作空间不存在")
        return ws

    @staticmethod
    async def update_workspace(
        db: AsyncSession,
        workspace_id: UUID,
        current_user: User,
        name: str | None = None,
        description: str | None = None,
    ) -> Workspace:
        ws = await WorkspaceService.get_workspace(db, workspace_id)
        # owner 或 admin 可更新
        if not _is_admin(current_user) and not await _is_workspace_owner(db, workspace_id, current_user.id):
            raise ForbiddenError(code="NOT_WORKSPACE_OWNER", message="仅工作空间创建者（组长）或管理员可编辑工作空间")
        if name is not None:
            ws.name = name
        if description is not None:
            ws.description = description
        await db.flush()
        await db.refresh(ws)
        return ws

    @staticmethod
    async def delete_workspace(
        db: AsyncSession, workspace_id: UUID, current_user: User
    ) -> None:
        ws = await WorkspaceService.get_workspace(db, workspace_id)
        if not _is_admin(current_user) and not await _is_workspace_owner(db, workspace_id, current_user.id):
            raise ForbiddenError(code="NOT_WORKSPACE_OWNER", message="仅工作空间创建者（组长）或管理员可删除工作空间")
        await db.delete(ws)
        await db.flush()

    # ── 成员管理 ──────────────────────────────────────────────

    @staticmethod
    async def list_members(
        db: AsyncSession, workspace_id: UUID
    ) -> list[WorkspaceMember]:
        """列出工作空间所有成员（含 owner）。"""
        result = await db.execute(
            select(WorkspaceMember)
            .options(selectinload(WorkspaceMember.user))
            .where(WorkspaceMember.workspace_id == workspace_id)
            .order_by(WorkspaceMember.created_at.asc())
        )
        return list(result.scalars().all())

    @staticmethod
    async def add_member(
        db: AsyncSession,
        workspace_id: UUID,
        target_user_id: UUID,
        current_user: User,
    ) -> WorkspaceMember:
        """向工作空间添加成员。

        仅工作空间 owner 或 admin 可操作。
        目标用户必须存在且为 active 状态。
        不可重复添加。
        """
        # 权限校验
        if not _is_admin(current_user) and not await _is_workspace_owner(db, workspace_id, current_user.id):
            raise ForbiddenError(code="NOT_WORKSPACE_OWNER", message="仅工作空间创建者（组长）或管理员可管理成员")

        # 工作空间存在性校验
        await WorkspaceService.get_workspace(db, workspace_id)

        # 目标用户存在且 active
        target_result = await db.execute(select(User).where(User.id == target_user_id))
        target_user = target_result.scalar_one_or_none()
        if not target_user:
            raise NotFoundError("目标用户不存在")
        if target_user.status != UserStatus.ACTIVE:
            raise AppError(code="USER_DISABLED", message="目标用户已被禁用，无法添加为成员", status_code=400)

        # 重复添加校验
        if await _is_workspace_member(db, workspace_id, target_user_id):
            raise ConflictError("该用户已经是工作空间成员")

        member = WorkspaceMember(
            workspace_id=workspace_id,
            user_id=target_user_id,
            role=WorkspaceMemberRole.MEMBER,
        )
        db.add(member)
        await db.flush()
        return member

    @staticmethod
    async def remove_member(
        db: AsyncSession,
        workspace_id: UUID,
        target_user_id: UUID,
        current_user: User,
    ) -> None:
        """从工作空间移除成员。

        owner 不可被移除；仅 owner 或 admin 可操作。
        """
        if not _is_admin(current_user) and not await _is_workspace_owner(db, workspace_id, current_user.id):
            raise ForbiddenError(code="NOT_WORKSPACE_OWNER", message="仅工作空间创建者（组长）或管理员可管理成员")

        result = await db.execute(
            select(WorkspaceMember).where(
                WorkspaceMember.workspace_id == workspace_id,
                WorkspaceMember.user_id == target_user_id,
            )
        )
        member = result.scalar_one_or_none()
        if not member:
            raise NotFoundError("该用户不是工作空间成员")

        # owner 不可被移除
        if member.role == WorkspaceMemberRole.OWNER:
            raise AppError(
                code="CANNOT_REMOVE_OWNER",
                message="工作空间创建者（组长）不可被移除",
                status_code=400,
            )

        await db.delete(member)
        await db.flush()


# ── Projects ──────────────────────────────────────────────────

class ProjectService:
    @staticmethod
    async def list_projects(
        db: AsyncSession,
        workspace_id: UUID | None = None,
        offset: int = 0,
        limit: int = 50,
        current_user: User | None = None,
    ) -> tuple[list[Project], int]:
        """列出项目。

        - 指定 workspace_id：返回该工作空间的所有项目（路由层已校验成员身份）
        - 未指定 workspace_id：
          - admin/super_admin 查看全部
          - 其他用户查看自己所在所有工作空间下的所有项目
        """
        q = select(Project)
        count_q = select(func.count()).select_from(Project)

        if workspace_id:
            q = q.where(Project.workspace_id == workspace_id)
            count_q = count_q.where(Project.workspace_id == workspace_id)
        elif current_user and not _is_admin(current_user):
            # 查询用户所在的所有工作空间 id
            member_ws_ids = (
                select(WorkspaceMember.workspace_id)
                .where(WorkspaceMember.user_id == current_user.id)
                .scalar_subquery()
            )
            q = q.where(Project.workspace_id.in_(member_ws_ids))
            count_q = count_q.where(Project.workspace_id.in_(member_ws_ids))

        total = (await db.execute(count_q)).scalar() or 0
        result = await db.execute(q.offset(offset).limit(limit).order_by(Project.created_at.desc()))
        return list(result.scalars().all()), total

    @staticmethod
    async def create_project(
        db: AsyncSession,
        workspace_id: UUID,
        owner_id: UUID,
        name: str,
        description: str | None = None,
    ) -> Project:
        """在指定工作空间下创建项目。

        路由层已校验调用者为 workspace owner 或 admin，此处不重复校验。
        """
        project = Project(
            workspace_id=workspace_id,
            owner_id=owner_id,
            name=name,
            description=description,
        )
        db.add(project)
        await db.flush()
        return project

    @staticmethod
    async def get_project(db: AsyncSession, project_id: UUID) -> Project:
        result = await db.execute(select(Project).where(Project.id == project_id))
        project = result.scalar_one_or_none()
        if not project:
            raise NotFoundError("项目不存在")
        return project

    @staticmethod
    async def _check_project_write_permission(
        db: AsyncSession, project: Project, current_user: User
    ) -> None:
        """校验用户是否有项目写权限。工作空间所有成员（owner 和 member）均可读写项目。"""
        if _is_admin(current_user):
            return
        # 单次查询获取成员记录，owner 和 member 均放行
        if not await _get_workspace_member(db, project.workspace_id, current_user.id):
            raise ForbiddenError(code="NOT_WORKSPACE_MEMBER", message="您不是该项目所属工作空间的成员")

    @staticmethod
    async def update_project(
        db: AsyncSession,
        project_id: UUID,
        current_user: User,
        name: str | None = None,
        description: str | None = None,
        settings: ProjectSettings | None = None,
        priority: str | None = None,
    ) -> Project:
        project = await ProjectService.get_project(db, project_id)
        await ProjectService._check_project_write_permission(db, project, current_user)
        if name is not None:
            project.name = name
        if description is not None:
            project.description = description
        if settings is not None:
            project.settings = settings.model_dump()
        if priority is not None:
            project.priority = priority
        await db.flush()
        await db.refresh(project)
        return project

    @staticmethod
    async def change_stage(
        db: AsyncSession, project_id: UUID, new_stage: str, current_user: User
    ) -> Project:
        project = await ProjectService.get_project(db, project_id)
        await ProjectService._check_project_write_permission(db, project, current_user)

        current = project.stage
        allowed = ALLOWED_TRANSITIONS.get(current, [])
        if new_stage not in allowed:
            raise BusinessError(
                code="INVALID_STAGE_TRANSITION",
                message=f"不允许从「{current}」变更到「{new_stage}」",
                detail={"current": current, "target": new_stage, "allowed": allowed},
            )
        project.stage = new_stage
        await db.flush()
        await db.refresh(project)
        return project

    @staticmethod
    async def delete_project(
        db: AsyncSession, project_id: UUID, current_user: User
    ) -> None:
        """删除项目。仅 workspace owner 或 admin 可删除，普通成员无删除权限。"""
        project = await ProjectService.get_project(db, project_id)
        # 删除操作权限更严格：仅 workspace owner 或 admin
        if not _is_admin(current_user) and not await _is_workspace_owner(db, project.workspace_id, current_user.id):
            raise ForbiddenError(code="NOT_WORKSPACE_OWNER", message="仅工作空间创建者（组长）或管理员可删除项目")
        await db.delete(project)
        await db.flush()


# ── Conversations ─────────────────────────────────────────────

class ConversationService:
    @staticmethod
    async def list_conversations(
        db: AsyncSession, project_id: UUID
    ) -> list[Conversation]:
        result = await db.execute(
            select(Conversation)
            .where(Conversation.project_id == project_id)
            .order_by(Conversation.created_at.desc())
        )
        return list(result.scalars().all())

    @staticmethod
    async def create_conversation(
        db: AsyncSession, project_id: UUID, title: str | None = None
    ) -> Conversation:
        conv = Conversation(project_id=project_id, title=title, messages={"items": []})
        db.add(conv)
        await db.flush()
        return conv
