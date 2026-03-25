"""Workspace, Project and Conversation CRUD service."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.errors import AppError, NotFoundError
from apps.server.models.project import Conversation, Project, Workspace
from apps.server.models.enums import ProjectStage


# ── Workspaces ────────────────────────────────────────────────

class WorkspaceService:
    @staticmethod
    async def list_workspaces(
        db: AsyncSession, owner_id: UUID, offset: int = 0, limit: int = 50
    ) -> tuple[list[Workspace], int]:
        q = select(Workspace).where(Workspace.owner_id == owner_id)
        count_q = select(func.count()).select_from(Workspace).where(Workspace.owner_id == owner_id)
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
            raise NotFoundError("Workspace not found")
        return ws

    @staticmethod
    async def update_workspace(db: AsyncSession, workspace_id: UUID, **kwargs) -> Workspace:
        ws = await WorkspaceService.get_workspace(db, workspace_id)
        for k, v in kwargs.items():
            if v is not None and hasattr(ws, k):
                setattr(ws, k, v)
        await db.flush()
        return ws

    @staticmethod
    async def delete_workspace(db: AsyncSession, workspace_id: UUID) -> None:
        ws = await WorkspaceService.get_workspace(db, workspace_id)
        await db.delete(ws)
        await db.flush()


# ── Projects ──────────────────────────────────────────────────

VALID_STAGES = set(ProjectStage)


class ProjectService:
    @staticmethod
    async def list_projects(
        db: AsyncSession,
        workspace_id: UUID,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[Project], int]:
        q = select(Project).where(Project.workspace_id == workspace_id)
        count_q = select(func.count()).select_from(Project).where(Project.workspace_id == workspace_id)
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
            raise NotFoundError("Project not found")
        return project

    @staticmethod
    async def update_project(db: AsyncSession, project_id: UUID, **kwargs) -> Project:
        project = await ProjectService.get_project(db, project_id)
        if "stage" in kwargs and kwargs["stage"] not in VALID_STAGES:
            raise AppError(status_code=400, detail=f"Invalid stage. Valid: {VALID_STAGES}")
        for k, v in kwargs.items():
            if v is not None and hasattr(project, k):
                setattr(project, k, v)
        await db.flush()
        return project

    @staticmethod
    async def delete_project(db: AsyncSession, project_id: UUID) -> None:
        project = await ProjectService.get_project(db, project_id)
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
