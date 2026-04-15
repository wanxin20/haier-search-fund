"""Project, ProjectMember and Conversation CRUD service."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.errors import AppError, NotFoundError, ForbiddenError, BusinessError, ConflictError
from apps.server.models.project import Conversation, Project, ProjectMember
from apps.server.models.user import User
from apps.server.models.enums import ProjectStage, UserRole, UserStatus, ProjectMemberRole
from apps.server.schemas.project import ProjectSettings
from apps.server.utils.search import keyword_ilike_clause
from apps.server.dependencies.project_access import (
    _is_admin, _is_project_member, _is_project_owner, _get_project_member,
)


# 合法的阶段转换路径（与 project_stages.json x-allowed-transitions 一致）
ALLOWED_TRANSITIONS: dict[str, list[str]] = {
    ProjectStage.PRE_INVESTMENT: [ProjectStage.IN_INVESTMENT],
    ProjectStage.IN_INVESTMENT: [ProjectStage.POST_INVESTMENT, ProjectStage.PRE_INVESTMENT],
    ProjectStage.POST_INVESTMENT: [ProjectStage.CLOSED, ProjectStage.IN_INVESTMENT],
    ProjectStage.CLOSED: [],  # 终态
}


# ── ProjectMembers ───────────────────────────────────────────

class ProjectMemberService:
    """项目成员管理。"""

    @staticmethod
    async def list_members(
        db: AsyncSession, project_id: UUID
    ) -> list[ProjectMember]:
        """列出项目所有成员（含 owner）。"""
        result = await db.execute(
            select(ProjectMember)
            .options(selectinload(ProjectMember.user))
            .where(ProjectMember.project_id == project_id)
            .order_by(ProjectMember.created_at.asc())
        )
        return list(result.scalars().all())

    @staticmethod
    async def add_member(
        db: AsyncSession,
        project_id: UUID,
        target_user_id: UUID,
        current_user: User,
    ) -> ProjectMember:
        """向项目添加成员。

        仅项目 owner（组长）或 admin 可操作。
        目标用户必须存在且为 active 状态。
        不可重复添加。
        """
        # 权限校验
        if not _is_admin(current_user) and not await _is_project_owner(db, project_id, current_user.id):
            raise ForbiddenError(code="NOT_PROJECT_OWNER", message="仅项目组长或管理员可管理成员")

        # 目标用户存在且 active
        target_result = await db.execute(select(User).where(User.id == target_user_id))
        target_user = target_result.scalar_one_or_none()
        if not target_user:
            raise NotFoundError("目标用户不存在")
        if target_user.status != UserStatus.ACTIVE:
            raise AppError(code="USER_DISABLED", message="目标用户已被禁用，无法添加为成员", status_code=400)

        # 重复添加校验
        if await _is_project_member(db, project_id, target_user_id):
            raise ConflictError("该用户已经是项目成员")

        member = ProjectMember(
            project_id=project_id,
            user_id=target_user_id,
            role=ProjectMemberRole.MEMBER,
        )
        db.add(member)
        await db.flush()
        return member

    @staticmethod
    async def remove_member(
        db: AsyncSession,
        project_id: UUID,
        target_user_id: UUID,
        current_user: User,
    ) -> None:
        """从项目移除成员。

        owner（组长）不可被移除；仅 owner 或 admin 可操作。
        """
        if not _is_admin(current_user) and not await _is_project_owner(db, project_id, current_user.id):
            raise ForbiddenError(code="NOT_PROJECT_OWNER", message="仅项目组长或管理员可管理成员")

        result = await db.execute(
            select(ProjectMember).where(
                ProjectMember.project_id == project_id,
                ProjectMember.user_id == target_user_id,
            )
        )
        member = result.scalar_one_or_none()
        if not member:
            raise NotFoundError("该用户不是项目成员")

        # owner 不可被移除
        if member.role == ProjectMemberRole.OWNER:
            raise AppError(
                code="CANNOT_REMOVE_OWNER",
                message="项目组长不可被移除",
                status_code=400,
            )

        await db.delete(member)
        await db.flush()


# ── Projects ──────────────────────────────────────────────────

class ProjectService:
    @staticmethod
    async def list_projects(
        db: AsyncSession,
        offset: int = 0,
        limit: int = 50,
        current_user: User | None = None,
        keyword: str | None = None,
    ) -> tuple[list[Project], int]:
        """列出项目。

        - admin/super_admin 查看全部
        - 其他用户查看自己是成员的项目
        """
        q = select(Project)
        count_q = select(func.count()).select_from(Project)

        if current_user and not _is_admin(current_user):
            # 查询用户所在的所有项目 id
            member_proj_ids = (
                select(ProjectMember.project_id)
                .where(ProjectMember.user_id == current_user.id)
                .scalar_subquery()
            )
            q = q.where(Project.id.in_(member_proj_ids))
            count_q = count_q.where(Project.id.in_(member_proj_ids))

        kw_clause = keyword_ilike_clause(keyword, Project.name, Project.description)
        if kw_clause is not None:
            q = q.where(kw_clause)
            count_q = count_q.where(kw_clause)

        total = (await db.execute(count_q)).scalar() or 0
        result = await db.execute(
            q.options(selectinload(Project.members))
            .offset(offset).limit(limit).order_by(Project.created_at.desc())
        )
        return list(result.scalars().all()), total

    @staticmethod
    async def create_project(
        db: AsyncSession,
        owner_id: UUID,
        name: str,
        description: str | None = None,
    ) -> Project:
        """创建项目，同时将创建者加入 project_members（role=owner）。

        项目名称唯一性由数据库 UNIQUE 约束保证，并发安全。
        """
        project = Project(
            owner_id=owner_id,
            name=name,
            description=description,
        )
        db.add(project)
        try:
            await db.flush()  # 获取 project.id，同时触发唯一约束校验
        except IntegrityError:
            await db.rollback()
            raise ConflictError("项目名称已存在")

        # 将创建者自动加入成员表，role=owner
        member = ProjectMember(
            project_id=project.id,
            user_id=owner_id,
            role=ProjectMemberRole.OWNER,
        )
        db.add(member)
        await db.flush()

        # 重新查询以预加载 members 关系，避免 async 上下文中触发同步懒加载
        result = await db.execute(
            select(Project).options(selectinload(Project.members)).where(Project.id == project.id)
        )
        return result.scalar_one()

    @staticmethod
    async def get_project(db: AsyncSession, project_id: UUID) -> Project:
        result = await db.execute(
            select(Project).options(selectinload(Project.members)).where(Project.id == project_id)
        )
        project = result.scalar_one_or_none()
        if not project:
            raise NotFoundError("项目不存在")
        return project

    @staticmethod
    async def _check_project_write_permission(
        db: AsyncSession, project: Project, current_user: User
    ) -> None:
        """校验用户是否有项目写权限。项目所有成员（owner 和 member）均可读写。"""
        if _is_admin(current_user):
            return
        if not await _get_project_member(db, project.id, current_user.id):
            raise ForbiddenError(code="NOT_PROJECT_MEMBER", message="您不是该项目的成员")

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
        try:
            await db.flush()
        except IntegrityError:
            await db.rollback()
            raise ConflictError("项目名称已存在")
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
        """删除项目。仅项目组长或 admin 可删除。"""
        project = await ProjectService.get_project(db, project_id)
        if not _is_admin(current_user) and not await _is_project_owner(db, project.id, current_user.id):
            raise ForbiddenError(code="NOT_PROJECT_OWNER", message="仅项目组长或管理员可删除项目")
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
