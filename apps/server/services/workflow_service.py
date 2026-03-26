"""Workflow CRUD service."""

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.errors import ForbiddenError, NotFoundError
from apps.server.models.project import Project
from apps.server.models.user import User
from apps.server.models.workflow import Workflow
from apps.server.models.enums import TriggerType, UserRole, WorkflowStatus
from apps.server.schemas.workflow import TriggerConfig, WorkflowStep


class WorkflowService:
    @staticmethod
    async def list_workflows(
        db: AsyncSession,
        project_id: UUID | None = None,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[Workflow], int]:
        q = select(Workflow)
        count_q = select(func.count()).select_from(Workflow)
        if project_id:
            q = q.where(Workflow.project_id == project_id)
            count_q = count_q.where(Workflow.project_id == project_id)
        total = (await db.execute(count_q)).scalar() or 0
        result = await db.execute(q.offset(offset).limit(limit).order_by(Workflow.created_at.desc()))
        return list(result.scalars().all()), total

    @staticmethod
    async def create_workflow(
        db: AsyncSession,
        project_id: UUID,
        name: str,
        description: str | None = None,
        trigger_type: str = "manual",
        trigger_config: TriggerConfig | None = None,
        steps: list[WorkflowStep] | None = None,
    ) -> Workflow:
        wf = Workflow(
            project_id=project_id,
            name=name,
            description=description,
            trigger_type=trigger_type,
            trigger_config=trigger_config.model_dump() if trigger_config else None,
            steps=[s.model_dump() for s in steps] if steps else None,
        )
        db.add(wf)
        await db.flush()
        return wf

    @staticmethod
    async def get_workflow(db: AsyncSession, workflow_id: UUID) -> Workflow:
        result = await db.execute(select(Workflow).where(Workflow.id == workflow_id))
        wf = result.scalar_one_or_none()
        if not wf:
            raise NotFoundError("工作流不存在")
        return wf

    @staticmethod
    async def _check_ownership(db: AsyncSession, wf: Workflow, current_user: User) -> None:
        """校验当前用户是否为工作流所属项目的 owner 或 admin"""
        if current_user.role in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
            return
        result = await db.execute(select(Project).where(Project.id == wf.project_id))
        project = result.scalar_one_or_none()
        if not project or project.owner_id != current_user.id:
            raise ForbiddenError(code="NOT_RESOURCE_OWNER", message="非资源所有者")

    @staticmethod
    async def update_workflow(
        db: AsyncSession,
        workflow_id: UUID,
        current_user: User,
        name: str | None = None,
        description: str | None = None,
        trigger_type: TriggerType | None = None,
        trigger_config: TriggerConfig | None = None,
        steps: list[WorkflowStep] | None = None,
        status: WorkflowStatus | None = None,
    ) -> Workflow:
        wf = await WorkflowService.get_workflow(db, workflow_id)
        await WorkflowService._check_ownership(db, wf, current_user)
        if name is not None:
            wf.name = name
        if description is not None:
            wf.description = description
        if trigger_type is not None:
            wf.trigger_type = trigger_type
        if trigger_config is not None:
            wf.trigger_config = trigger_config.model_dump()
        if steps is not None:
            wf.steps = [s.model_dump() for s in steps]
        if status is not None:
            wf.status = status
        await db.flush()
        return wf

    @staticmethod
    async def delete_workflow(
        db: AsyncSession, workflow_id: UUID, current_user: User
    ) -> None:
        wf = await WorkflowService.get_workflow(db, workflow_id)
        await WorkflowService._check_ownership(db, wf, current_user)
        await db.delete(wf)
        await db.flush()

    @staticmethod
    async def mark_run(db: AsyncSession, workflow_id: UUID) -> Workflow:
        wf = await WorkflowService.get_workflow(db, workflow_id)
        wf.run_count += 1
        wf.last_run_at = datetime.now(timezone.utc).isoformat()
        await db.flush()
        return wf
