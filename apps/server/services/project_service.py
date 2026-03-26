"""Workspace, Project and Conversation CRUD service."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.errors import AppError, NotFoundError, ForbiddenError, BusinessError
from apps.server.models.project import Conversation, Project, Workspace
from apps.server.models.user import User
from apps.server.models.enums import ProjectStage, UserRole
from apps.server.schemas.project import ProjectSettings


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
        # admin/super_admin 可查看全部
        if current_user.role in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
            q = select(Workspace)
            count_q = select(func.count()).select_from(Workspace)
        else:
            q = select(Workspace).where(Workspace.owner_id == current_user.id)
            count_q = select(func.count()).select_from(Workspace).where(Workspace.owner_id == current_user.id)
        total = (await db.execute(count_q)).scalar() or 0
        result = await db.execute(q.offset(offset).limit(limit).order_by(Workspace.created_at.desc()))
        return list(result.scalars().all()), total

    @staticmethod
    async def create_workspace(
        db: AsyncSession, owner_id: UUID, name: str, description: str | None = None
    ) -> Workspace:
        ws = Workspace(name=name, description=description, owner_id=owner_id)
        db.add(ws)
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
        if ws.owner_id != current_user.id and current_user.role not in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
            raise ForbiddenError(code="NOT_RESOURCE_OWNER", message="非资源所有者")
        if name is not None:
            ws.name = name
        if description is not None:
            ws.description = description
        await db.flush()
        return ws

    @staticmethod
    async def delete_workspace(
        db: AsyncSession, workspace_id: UUID, current_user: User
    ) -> None:
        ws = await WorkspaceService.get_workspace(db, workspace_id)
        if ws.owner_id != current_user.id and current_user.role not in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
            raise ForbiddenError(code="NOT_RESOURCE_OWNER", message="非资源所有者")
        await db.delete(ws)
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
        q = select(Project)
        count_q = select(func.count()).select_from(Project)
        if workspace_id:
            q = q.where(Project.workspace_id == workspace_id)
            count_q = count_q.where(Project.workspace_id == workspace_id)
        elif current_user and current_user.role not in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
            q = q.where(Project.owner_id == current_user.id)
            count_q = count_q.where(Project.owner_id == current_user.id)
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
        if project.owner_id != current_user.id and current_user.role not in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
            raise ForbiddenError(code="NOT_RESOURCE_OWNER", message="非资源所有者")
        if name is not None:
            project.name = name
        if description is not None:
            project.description = description
        if settings is not None:
            project.settings = settings.model_dump()
        if priority is not None:
            project.priority = priority
        await db.flush()
        return project

    @staticmethod
    async def change_stage(
        db: AsyncSession, project_id: UUID, new_stage: str, current_user: User
    ) -> Project:
        project = await ProjectService.get_project(db, project_id)
        if project.owner_id != current_user.id and current_user.role not in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
            raise ForbiddenError(code="NOT_RESOURCE_OWNER", message="非资源所有者")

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
        return project

    @staticmethod
    async def delete_project(
        db: AsyncSession, project_id: UUID, current_user: User
    ) -> None:
        project = await ProjectService.get_project(db, project_id)
        if project.owner_id != current_user.id and current_user.role not in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
            raise ForbiddenError(code="NOT_RESOURCE_OWNER", message="非资源所有者")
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
