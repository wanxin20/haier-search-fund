"""Workflow CRUD service."""

from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.errors import NotFoundError
from apps.server.models.workflow import Workflow


class WorkflowService:
    @staticmethod
    async def list_workflows(
        db: AsyncSession, project_id: UUID, offset: int = 0, limit: int = 50
    ) -> tuple[list[Workflow], int]:
        q = select(Workflow).where(Workflow.project_id == project_id)
        count_q = select(func.count()).select_from(Workflow).where(Workflow.project_id == project_id)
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
        trigger_config: dict | None = None,
        steps: dict | None = None,
    ) -> Workflow:
        wf = Workflow(
            project_id=project_id,
            name=name,
            description=description,
            trigger_type=trigger_type,
            trigger_config=trigger_config,
            steps=steps,
        )
        db.add(wf)
        await db.flush()
        return wf

    @staticmethod
    async def get_workflow(db: AsyncSession, workflow_id: UUID) -> Workflow:
        result = await db.execute(select(Workflow).where(Workflow.id == workflow_id))
        wf = result.scalar_one_or_none()
        if not wf:
            raise NotFoundError("Workflow not found")
        return wf

    @staticmethod
    async def update_workflow(db: AsyncSession, workflow_id: UUID, **kwargs) -> Workflow:
        wf = await WorkflowService.get_workflow(db, workflow_id)
        for k, v in kwargs.items():
            if v is not None and hasattr(wf, k):
                setattr(wf, k, v)
        await db.flush()
        return wf

    @staticmethod
    async def delete_workflow(db: AsyncSession, workflow_id: UUID) -> None:
        wf = await WorkflowService.get_workflow(db, workflow_id)
        await db.delete(wf)
        await db.flush()

    @staticmethod
    async def mark_run(db: AsyncSession, workflow_id: UUID) -> Workflow:
        wf = await WorkflowService.get_workflow(db, workflow_id)
        wf.run_count += 1
        wf.last_run_at = datetime.now(timezone.utc).isoformat()
        await db.flush()
        return wf
