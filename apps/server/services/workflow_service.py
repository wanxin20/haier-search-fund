"""Workflow CRUD service —— 工作流已与项目解耦，所有登录用户可见。"""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.errors import NotFoundError
from apps.server.models.workflow import Workflow
from apps.server.models.enums import TriggerType, WorkflowStatus
from apps.server.schemas.workflow import TriggerConfig, WorkflowStep


class WorkflowService:
    @staticmethod
    async def list_workflows(
        db: AsyncSession,
        offset: int = 0,
        limit: int = 50,
    ) -> tuple[list[Workflow], int]:
        total = (await db.execute(select(func.count()).select_from(Workflow))).scalar() or 0
        result = await db.execute(
            select(Workflow).offset(offset).limit(limit).order_by(Workflow.created_at.desc())
        )
        return list(result.scalars().all()), total

    @staticmethod
    async def create_workflow(
        db: AsyncSession,
        name: str,
        description: str | None = None,
        trigger_type: str = "manual",
        trigger_config: TriggerConfig | None = None,
        steps: list[WorkflowStep] | None = None,
    ) -> Workflow:
        # 自动补全节点 id（前端可能不传）
        if steps:
            for s in steps:
                if not s.id:
                    s.id = str(uuid4())
        wf = Workflow(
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
    async def update_workflow(
        db: AsyncSession,
        workflow_id: UUID,
        name: str | None = None,
        description: str | None = None,
        trigger_type: TriggerType | None = None,
        trigger_config: TriggerConfig | None = None,
        steps: list[WorkflowStep] | None = None,
        status: WorkflowStatus | None = None,
    ) -> Workflow:
        wf = await WorkflowService.get_workflow(db, workflow_id)
        if name is not None:
            wf.name = name
        if description is not None:
            wf.description = description
        if trigger_type is not None:
            wf.trigger_type = trigger_type
        if trigger_config is not None:
            wf.trigger_config = trigger_config.model_dump()
        if steps is not None:
            for s in steps:
                if not s.id:
                    s.id = str(uuid4())
            wf.steps = [s.model_dump() for s in steps]
        if status is not None:
            wf.status = status
        await db.flush()
        await db.refresh(wf)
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
        await db.refresh(wf)
        return wf
