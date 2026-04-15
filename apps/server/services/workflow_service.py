"""Workflow CRUD service —— 列表所有人可见，编辑仅创建者本人或 admin。"""

from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.errors import ForbiddenError, NotFoundError
from apps.server.models.enums import TriggerType, UserRole, WorkflowStatus
from apps.server.models.user import User
from apps.server.models.workflow import Workflow
from apps.server.schemas.workflow import TriggerConfig, WorkflowStep, WorkflowVariable
from apps.server.utils.search import keyword_ilike_clause


def _is_admin(user: User) -> bool:
    return user.role in (UserRole.ADMIN, UserRole.SUPER_ADMIN)


def _check_owner(wf: Workflow, current_user: User) -> None:
    """编辑权限校验：admin 或工作流创建者本人。"""
    if _is_admin(current_user):
        return
    if wf.user_id is None or wf.user_id != current_user.id:
        raise ForbiddenError(code="NOT_WORKFLOW_OWNER", message="只能编辑自己创建的工作流")


class WorkflowService:
    @staticmethod
    async def list_workflows(
        db: AsyncSession,
        offset: int = 0,
        limit: int = 50,
        keyword: str | None = None,
    ) -> tuple[list[tuple[Workflow, str | None]], int]:
        """返回 [(workflow, 创建人显示名), ...]，显示名优先 display_name，回退 username。"""
        count_q = select(func.count()).select_from(Workflow)
        stmt = (
            select(Workflow, User.display_name, User.username)
            .outerjoin(User, Workflow.user_id == User.id)
        )
        kw_clause = keyword_ilike_clause(
            keyword, Workflow.name, Workflow.description, User.display_name, User.username
        )
        if kw_clause is not None:
            stmt = stmt.where(kw_clause)
            count_q = (
                select(func.count())
                .select_from(Workflow)
                .outerjoin(User, Workflow.user_id == User.id)
                .where(kw_clause)
            )
        total = (await db.execute(count_q)).scalar() or 0
        result = await db.execute(
            stmt.offset(offset).limit(limit).order_by(Workflow.created_at.desc())
        )
        items: list[tuple[Workflow, str | None]] = [
            (wf, (display or username)) for wf, display, username in result.all()
        ]
        return items, total

    @staticmethod
    async def get_workflow_with_user_name(
        db: AsyncSession, workflow_id: UUID
    ) -> tuple[Workflow, str | None]:
        result = await db.execute(
            select(Workflow, User.display_name, User.username)
            .outerjoin(User, Workflow.user_id == User.id)
            .where(Workflow.id == workflow_id)
        )
        row = result.first()
        if not row:
            raise NotFoundError("工作流不存在")
        wf, display, username = row
        return wf, (display or username)

    @staticmethod
    async def create_workflow(
        db: AsyncSession,
        user_id: UUID,
        name: str,
        description: str | None = None,
        trigger_type: str = "manual",
        trigger_config: TriggerConfig | None = None,
        steps: list[WorkflowStep] | None = None,
        variables: list[WorkflowVariable] | None = None,
        source_session_id: str | None = None,
        source_project_id: UUID | None = None,
    ) -> Workflow:
        # 自动补全指令 id 和 order
        if steps:
            for i, s in enumerate(steps):
                if not s.id:
                    s.id = str(uuid4())
                if s.order is None or s.order == 0:
                    s.order = i
        wf = Workflow(
            user_id=user_id,
            name=name,
            description=description,
            trigger_type=trigger_type,
            trigger_config=trigger_config.model_dump() if trigger_config else None,
            steps=[s.model_dump() for s in steps] if steps else None,
            variables=[v.model_dump() for v in variables] if variables else None,
            source_session_id=source_session_id,
            source_project_id=source_project_id,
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
        current_user: User,
        name: str | None = None,
        description: str | None = None,
        trigger_type: TriggerType | None = None,
        trigger_config: TriggerConfig | None = None,
        steps: list[WorkflowStep] | None = None,
        variables: list[WorkflowVariable] | None = None,
        status: WorkflowStatus | None = None,
    ) -> Workflow:
        wf = await WorkflowService.get_workflow(db, workflow_id)
        _check_owner(wf, current_user)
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
        if variables is not None:
            wf.variables = [v.model_dump() for v in variables]
        if status is not None:
            wf.status = status
        await db.flush()
        await db.refresh(wf)
        return wf

    @staticmethod
    async def delete_workflow(
        db: AsyncSession, workflow_id: UUID, current_user: User
    ) -> None:
        wf = await WorkflowService.get_workflow(db, workflow_id)
        _check_owner(wf, current_user)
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
