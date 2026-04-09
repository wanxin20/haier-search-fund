"""Analytics / dashboard data service."""

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.models.audit import AuditLog
from apps.server.models.file import File
from apps.server.models.memory import Memory
from apps.server.models.project import Project
from apps.server.models.skill import Skill
from apps.server.models.user import User
from apps.server.models.workflow import Workflow
from apps.server.schemas.admin import DashboardResponse, RecentAudit


class AnalyticsService:
    @staticmethod
    async def dashboard(db: AsyncSession) -> DashboardResponse:
        """Return aggregate counts for the admin dashboard."""
        users = (await db.execute(select(func.count()).select_from(User))).scalar() or 0
        projects = (await db.execute(select(func.count()).select_from(Project))).scalar() or 0
        files = (await db.execute(select(func.count()).select_from(File))).scalar() or 0
        skills = (await db.execute(select(func.count()).select_from(Skill))).scalar() or 0
        memories = (await db.execute(select(func.count()).select_from(Memory))).scalar() or 0
        workflows = (await db.execute(select(func.count()).select_from(Workflow))).scalar() or 0

        # Skills by status
        skill_status_rows = await db.execute(
            select(Skill.status, func.count()).group_by(Skill.status)
        )
        skills_by_status = {row[0]: row[1] for row in skill_status_rows.all()}

        # Projects by stage
        stage_rows = await db.execute(
            select(Project.stage, func.count()).group_by(Project.stage)
        )
        projects_by_stage = {row[0]: row[1] for row in stage_rows.all()}

        # Recent audit entries
        recent_audits = await db.execute(
            select(AuditLog).order_by(AuditLog.created_at.desc()).limit(20)
        )

        return DashboardResponse(
            users=users,
            projects=projects,
            projects_by_stage=projects_by_stage,
            files=files,
            skills=skills,
            skills_by_status=skills_by_status,
            memories=memories,
            workflows=workflows,
            recent_audits=[
                RecentAudit(
                    id=str(a.id),
                    action=a.action,
                    resource_type=a.resource_type,
                    resource_id=a.resource_id,
                    created_at=a.created_at.isoformat() if a.created_at else None,
                )
                for a in recent_audits.scalars().all()
            ],
        )

    @staticmethod
    async def audit_logs(
        db: AsyncSession,
        offset: int = 0,
        limit: int = 50,
        action: str | None = None,
        resource_type: str | None = None,
    ) -> tuple[list[tuple[AuditLog, str | None]], int]:
        """返回 (AuditLog, username) 元组列表和总数。"""
        q = (
            select(AuditLog, User.username)
            .outerjoin(User, AuditLog.user_id == User.id)
        )
        count_q = select(func.count()).select_from(AuditLog)
        if action:
            q = q.where(AuditLog.action == action)
            count_q = count_q.where(AuditLog.action == action)
        if resource_type:
            q = q.where(AuditLog.resource_type == resource_type)
            count_q = count_q.where(AuditLog.resource_type == resource_type)
        total = (await db.execute(count_q)).scalar() or 0
        result = await db.execute(
            q.order_by(AuditLog.created_at.desc()).offset(offset).limit(limit)
        )
        return list(result.all()), total
