"""Skill lifecycle management service."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.errors import BusinessError, ConflictError, ForbiddenError, NotFoundError
from apps.server.models.skill import Skill, SkillInstallation, SkillReview
from apps.server.models.user import User
from apps.server.models.enums import SkillStatus, ReviewStatus, RiskLevel, UserRole
from apps.server.schemas.skill import SkillManifest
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
        manifest: SkillManifest | None = None,
    ) -> Skill:
        skill = Skill(
            name=name,
            slug=slug,
            description=description,
            author_id=author_id,
            code=code,
            manifest=manifest.model_dump() if manifest else None,
        )
        db.add(skill)
        await db.flush()
        return skill

    @staticmethod
    async def get_skill(db: AsyncSession, skill_id: UUID) -> Skill:
        result = await db.execute(select(Skill).where(Skill.id == skill_id))
        skill = result.scalar_one_or_none()
        if not skill:
            raise NotFoundError("技能不存在")
        return skill

    @staticmethod
    async def update_skill(
        db: AsyncSession,
        skill_id: UUID,
        current_user: User,
        name: str | None = None,
        description: str | None = None,
        code: str | None = None,
        manifest: SkillManifest | None = None,
        version: str | None = None,
    ) -> Skill:
        skill = await SkillService.get_skill(db, skill_id)
        if skill.author_id != current_user.id and current_user.role not in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
            raise ForbiddenError(code="NOT_RESOURCE_OWNER", message="非技能作者")
        if name is not None:
            skill.name = name
        if description is not None:
            skill.description = description
        if code is not None:
            skill.code = code
        if manifest is not None:
            skill.manifest = manifest.model_dump()
        if version is not None:
            skill.version = version
        await db.flush()
        return skill

    @staticmethod
    async def submit_for_review(db: AsyncSession, skill_id: UUID) -> Skill:
        skill = await SkillService.get_skill(db, skill_id)
        if skill.status != SkillStatus.DRAFT:
            raise BusinessError(
                code="BUSINESS_RULE_VIOLATION", message="只有草稿状态的技能可以提交审核"
            )
        scan_result = SkillScanner.scan(skill.code)
        if scan_result.risk_level == RiskLevel.CRITICAL:
            raise BusinessError(
                code="SKILL_SCAN_FAILED",
                message="技能安全扫描未通过",
                detail={"violations": [i.model_dump() for i in scan_result.issues]},
            )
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
            raise BusinessError(
                code="BUSINESS_RULE_VIOLATION", message="技能未处于待审核状态"
            )

        scan_result = SkillScanner.scan(skill.code)
        review = SkillReview(
            skill_id=skill_id,
            reviewer_id=reviewer_id,
            status=ReviewStatus.APPROVED if approved else ReviewStatus.REJECTED,
            comment=comment,
            scan_result=scan_result.model_dump(),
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
    async def publish_skill(db: AsyncSession, skill_id: UUID) -> Skill:
        skill = await SkillService.get_skill(db, skill_id)
        if skill.status == SkillStatus.ARCHIVED:
            skill.status = SkillStatus.PUBLISHED
            skill.is_public = True
        elif skill.status != SkillStatus.PUBLISHED:
            raise BusinessError(code="SKILL_NOT_APPROVED", message="技能未通过审核，无法发布")
        await db.flush()
        return skill

    @staticmethod
    async def archive_skill(db: AsyncSession, skill_id: UUID) -> Skill:
        skill = await SkillService.get_skill(db, skill_id)
        skill.status = SkillStatus.ARCHIVED
        skill.is_public = False
        await db.flush()
        return skill

    @staticmethod
    async def install_skill(
        db: AsyncSession, skill_id: UUID, project_id: UUID
    ) -> SkillInstallation:
        skill = await SkillService.get_skill(db, skill_id)
        if skill.status != SkillStatus.PUBLISHED:
            raise BusinessError(
                code="SKILL_NOT_APPROVED", message="只能安装已发布的技能"
            )

        existing = await db.execute(
            select(SkillInstallation).where(
                SkillInstallation.skill_id == skill_id,
                SkillInstallation.project_id == project_id,
            )
        )
        if existing.scalar_one_or_none():
            raise ConflictError(message="该技能已安装到此项目")

        installation = SkillInstallation(
            skill_id=skill_id,
            project_id=project_id,
            installed_version=skill.version,
        )
        db.add(installation)
        skill.downloads += 1
        await db.flush()
        return installation
