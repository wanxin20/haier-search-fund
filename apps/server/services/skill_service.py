"""Skill lifecycle management service."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.errors import AppError, NotFoundError
from apps.server.models.skill import Skill, SkillInstallation, SkillReview
from apps.server.models.enums import SkillStatus, ReviewStatus, RiskLevel
from apps.server.services.skill_scanner import SkillScanner


class SkillService:
    @staticmethod
    async def list_skills(
        db: AsyncSession,
        offset: int = 0,
        limit: int = 50,
        status: str | None = None,
        author_id: UUID | None = None,
    ) -> tuple[list[Skill], int]:
        q = select(Skill)
        count_q = select(func.count()).select_from(Skill)
        if status:
            q = q.where(Skill.status == status)
            count_q = count_q.where(Skill.status == status)
        if author_id:
            q = q.where(Skill.author_id == author_id)
            count_q = count_q.where(Skill.author_id == author_id)
        total = (await db.execute(count_q)).scalar() or 0
        result = await db.execute(q.offset(offset).limit(limit).order_by(Skill.created_at.desc()))
        return list(result.scalars().all()), total

    @staticmethod
    async def create_skill(
        db: AsyncSession,
        author_id: UUID,
        name: str,
        slug: str,
        code: str,
        description: str | None = None,
        manifest: dict | None = None,
    ) -> Skill:
        skill = Skill(
            name=name,
            slug=slug,
            description=description,
            author_id=author_id,
            code=code,
            manifest=manifest,
        )
        db.add(skill)
        await db.flush()
        return skill

    @staticmethod
    async def get_skill(db: AsyncSession, skill_id: UUID) -> Skill:
        result = await db.execute(select(Skill).where(Skill.id == skill_id))
        skill = result.scalar_one_or_none()
        if not skill:
            raise NotFoundError("Skill not found")
        return skill

    @staticmethod
    async def update_skill(db: AsyncSession, skill_id: UUID, **kwargs) -> Skill:
        skill = await SkillService.get_skill(db, skill_id)
        for k, v in kwargs.items():
            if v is not None and hasattr(skill, k):
                setattr(skill, k, v)
        await db.flush()
        return skill

    @staticmethod
    async def submit_for_review(db: AsyncSession, skill_id: UUID) -> Skill:
        skill = await SkillService.get_skill(db, skill_id)
        if skill.status != SkillStatus.DRAFT:
            raise AppError(status_code=400, detail="Only draft skills can be submitted")
        # Run security scan
        scan_result = SkillScanner.scan(skill.code)
        if scan_result["risk_level"] == RiskLevel.CRITICAL:
            raise AppError(status_code=400, detail=f"Code failed security scan: {scan_result['issues']}")
        skill.status = SkillStatus.SUBMITTED
        await db.flush()
        return skill

    @staticmethod
    async def review_skill(
        db: AsyncSession,
        skill_id: UUID,
        reviewer_id: UUID,
        approved: bool,
        comment: str | None = None,
    ) -> SkillReview:
        skill = await SkillService.get_skill(db, skill_id)
        if skill.status != SkillStatus.SUBMITTED:
            raise AppError(status_code=400, detail="Skill is not in submitted state")

        scan_result = SkillScanner.scan(skill.code)
        review = SkillReview(
            skill_id=skill_id,
            reviewer_id=reviewer_id,
            status=ReviewStatus.APPROVED if approved else ReviewStatus.REJECTED,
            comment=comment,
            scan_result=scan_result,
        )
        db.add(review)

        if approved:
            skill.status = SkillStatus.PUBLISHED
            skill.is_public = True
        else:
            skill.status = SkillStatus.DRAFT

        await db.flush()
        return review

    @staticmethod
    async def archive_skill(db: AsyncSession, skill_id: UUID) -> Skill:
        skill = await SkillService.get_skill(db, skill_id)
        skill.status = SkillStatus.ARCHIVED
        await db.flush()
        return skill

    @staticmethod
    async def install_skill(
        db: AsyncSession, skill_id: UUID, project_id: UUID
    ) -> SkillInstallation:
        skill = await SkillService.get_skill(db, skill_id)
        if skill.status != SkillStatus.PUBLISHED:
            raise AppError(status_code=400, detail="Can only install published skills")

        existing = await db.execute(
            select(SkillInstallation).where(
                SkillInstallation.skill_id == skill_id,
                SkillInstallation.project_id == project_id,
            )
        )
        if existing.scalar_one_or_none():
            raise AppError(status_code=409, detail="Skill already installed in this project")

        installation = SkillInstallation(
            skill_id=skill_id,
            project_id=project_id,
            installed_version=skill.version,
        )
        db.add(installation)
        skill.downloads += 1
        await db.flush()
        return installation
