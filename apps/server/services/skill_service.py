"""技能生命周期管理服务 — Agent Skills 标准格式。

管理技能的创建、编辑、提交审核、审核、发布、下架、安装、下载全流程。
技能内容为 Markdown 提示词模板（SKILL.md），无需代码安全扫描。
"""

from __future__ import annotations

import io
import logging
import posixpath
import re
import zipfile
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.errors import (
    BusinessError, ConflictError, ForbiddenError, NotFoundError,
)
from apps.server.models.enums import ReviewStatus, SkillFileType, SkillStatus, UserRole
from apps.server.models.skill import Skill, SkillFile, SkillInstallation, SkillReview
from apps.server.models.user import User

logger = logging.getLogger(__name__)

# ── slug 格式校验（Agent Skills 规范: a-z0-9 + 连字符，1-64 字符） ──
_SLUG_PATTERN: re.Pattern[str] = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?$")

# ── 附件路径允许的前缀 ──
_ALLOWED_PATH_PREFIXES: tuple[str, ...] = ("scripts/", "references/", "assets/")

# ── 限制常量 ──
MAX_CONTENT_LENGTH: int = 50000    # SKILL.md body 最大字符数
MAX_FILES_PER_SKILL: int = 20     # 单技能最多附件数
MAX_TEXT_FILE_SIZE: int = 1048576  # 文本附件最大 1MB


def _validate_slug(slug: str) -> None:
    """校验技能标识是否符合 Agent Skills 命名规范。"""
    if not slug or len(slug) > 64:
        raise BusinessError(
            message="技能标识(slug)长度须为 1-64 字符",
        )
    if "--" in slug:
        raise BusinessError(
            message="技能标识(slug)不允许连续连字符(--)",
        )
    if not _SLUG_PATTERN.match(slug):
        raise BusinessError(
            message="技能标识(slug)仅允许小写字母、数字、连字符，不能以连字符开头或结尾",
        )


def _validate_file_path(path: str) -> None:
    """校验附件路径安全性：禁止路径穿越，必须以允许的前缀开头。"""
    normalized: str = posixpath.normpath(path)
    if ".." in normalized or normalized.startswith("/"):
        raise BusinessError(message=f"附件路径不合法: {path}")
    if not any(normalized.startswith(p) for p in _ALLOWED_PATH_PREFIXES):
        raise BusinessError(
            message=f"附件路径须以 scripts/ / references/ / assets/ 开头，当前: {path}",
        )


def _check_owner_or_admin(skill: Skill, user: User) -> None:
    """校验当前用户是技能作者或管理员。"""
    if skill.author_id != user.id and user.role not in (UserRole.ADMIN, UserRole.SUPER_ADMIN):
        raise ForbiddenError(code="NOT_RESOURCE_OWNER", message="非技能作者，无权操作")


class SkillService:
    """技能 CRUD + 生命周期管理。"""

    # ── 列表 ──────────────────────────────────────────────────

    @staticmethod
    async def list_skills(
        db: AsyncSession,
        offset: int = 0,
        limit: int = 50,
        status: str | None = None,
        category: str | None = None,
        author_id: UUID | None = None,
    ) -> tuple[list[Skill], int]:
        """查询技能列表，支持状态、分类、作者过滤。"""
        q = select(Skill)
        count_q = select(func.count()).select_from(Skill)
        if status:
            q = q.where(Skill.status == status)
            count_q = count_q.where(Skill.status == status)
        if category:
            q = q.where(Skill.category == category)
            count_q = count_q.where(Skill.category == category)
        if author_id:
            q = q.where(Skill.author_id == author_id)
            count_q = count_q.where(Skill.author_id == author_id)
        total: int = (await db.execute(count_q)).scalar() or 0
        result = await db.execute(
            q.offset(offset).limit(limit).order_by(Skill.created_at.desc()),
        )
        return list(result.scalars().all()), total

    # ── CRUD ──────────────────────────────────────────────────

    @staticmethod
    async def create_skill(
        db: AsyncSession,
        author_id: UUID,
        name: str,
        slug: str,
        description: str = "",
        content: str = "",
        category: str | None = None,
        tags: list[str] | None = None,
        version: str = "0.1.0",
        license_: str | None = None,
        compatibility: str | None = None,
        allowed_tools: str | None = None,
    ) -> Skill:
        """创建技能（草稿状态）。"""
        _validate_slug(slug)
        if len(content) > MAX_CONTENT_LENGTH:
            raise BusinessError(message=f"技能内容超过最大长度 {MAX_CONTENT_LENGTH} 字符")

        skill: Skill = Skill(
            name=name,
            slug=slug,
            description=description,
            content=content,
            author_id=author_id,
            category=category,
            tags=tags or [],
            version=version,
            license=license_,
            compatibility=compatibility,
            allowed_tools=allowed_tools,
        )
        db.add(skill)
        await db.flush()
        return skill

    @staticmethod
    async def get_skill(db: AsyncSession, skill_id: UUID) -> Skill:
        """按 ID 获取技能，不存在则抛出 NotFoundError。"""
        result = await db.execute(select(Skill).where(Skill.id == skill_id))
        skill: Skill | None = result.scalar_one_or_none()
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
        content: str | None = None,
        category: str | None = None,
        tags: list[str] | None = None,
        version: str | None = None,
        license_: str | None = None,
        compatibility: str | None = None,
        allowed_tools: str | None = None,
    ) -> Skill:
        """更新技能字段（仅作者或管理员可操作）。"""
        skill: Skill = await SkillService.get_skill(db, skill_id)
        _check_owner_or_admin(skill, current_user)

        if name is not None:
            skill.name = name
        if description is not None:
            skill.description = description
        if content is not None:
            if len(content) > MAX_CONTENT_LENGTH:
                raise BusinessError(message=f"技能内容超过最大长度 {MAX_CONTENT_LENGTH} 字符")
            skill.content = content
        if category is not None:
            skill.category = category
        if tags is not None:
            skill.tags = tags
        if version is not None:
            skill.version = version
        if license_ is not None:
            skill.license = license_
        if compatibility is not None:
            skill.compatibility = compatibility
        if allowed_tools is not None:
            skill.allowed_tools = allowed_tools
        await db.flush()
        return skill

    @staticmethod
    async def delete_skill(
        db: AsyncSession, skill_id: UUID, current_user: User,
    ) -> None:
        """删除技能（仅 DRAFT/ARCHIVED 状态且为作者或管理员）。"""
        skill: Skill = await SkillService.get_skill(db, skill_id)
        _check_owner_or_admin(skill, current_user)
        if skill.status not in (SkillStatus.DRAFT, SkillStatus.ARCHIVED):
            raise BusinessError(
                message="只有草稿或已下架状态的技能可以删除",
            )
        await db.delete(skill)
        await db.flush()

    # ── 生命周期操作 ──────────────────────────────────────────

    @staticmethod
    async def submit_for_review(
        db: AsyncSession, skill_id: UUID, current_user: User,
    ) -> Skill:
        """提交审核 — 校验必填字段完整性和 slug 格式。"""
        skill: Skill = await SkillService.get_skill(db, skill_id)
        _check_owner_or_admin(skill, current_user)
        if skill.status != SkillStatus.DRAFT:
            raise BusinessError(message="只有草稿状态的技能可以提交审核")
        _validate_slug(skill.slug)
        if not skill.description.strip():
            raise BusinessError(message="技能描述(description)不能为空")
        if not skill.content.strip():
            raise BusinessError(message="技能内容(SKILL.md body)不能为空")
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
        """审核技能 — 人工审核提示词质量和合规性。"""
        skill: Skill = await SkillService.get_skill(db, skill_id)
        if skill.status != SkillStatus.SUBMITTED:
            raise BusinessError(message="技能未处于待审核状态")

        review: SkillReview = SkillReview(
            skill_id=skill_id,
            reviewer_id=reviewer_id,
            status=ReviewStatus.APPROVED if approved else ReviewStatus.REJECTED,
            comment=comment,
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
        """发布/重新上架技能。"""
        skill: Skill = await SkillService.get_skill(db, skill_id)
        if skill.status == SkillStatus.ARCHIVED:
            skill.status = SkillStatus.PUBLISHED
            skill.is_public = True
        elif skill.status != SkillStatus.PUBLISHED:
            raise BusinessError(message="技能未通过审核，无法发布")
        await db.flush()
        return skill

    @staticmethod
    async def archive_skill(db: AsyncSession, skill_id: UUID) -> Skill:
        """下架技能。"""
        skill: Skill = await SkillService.get_skill(db, skill_id)
        skill.status = SkillStatus.ARCHIVED
        skill.is_public = False
        await db.flush()
        return skill

    @staticmethod
    async def install_skill(
        db: AsyncSession, skill_id: UUID, project_id: UUID,
    ) -> SkillInstallation:
        """安装技能到项目（仅已发布技能可安装，防重复）。"""
        skill: Skill = await SkillService.get_skill(db, skill_id)
        if skill.status != SkillStatus.PUBLISHED:
            raise BusinessError(message="只能安装已发布的技能")

        existing = await db.execute(
            select(SkillInstallation).where(
                SkillInstallation.skill_id == skill_id,
                SkillInstallation.project_id == project_id,
            ),
        )
        if existing.scalar_one_or_none():
            raise ConflictError(message="该技能已安装到此项目")

        installation: SkillInstallation = SkillInstallation(
            skill_id=skill_id,
            project_id=project_id,
            installed_version=skill.version,
        )
        db.add(installation)
        skill.downloads += 1
        await db.flush()
        return installation

    # ── 附件管理 ──────────────────────────────────────────────

    @staticmethod
    async def add_file(
        db: AsyncSession,
        skill_id: UUID,
        current_user: User,
        file_type: str,
        file_path: str,
        file_name: str,
        content: str | None = None,
        storage_key: str | None = None,
        mime_type: str | None = None,
        size: int = 0,
    ) -> SkillFile:
        """为技能添加附件（scripts/references/assets）。"""
        skill: Skill = await SkillService.get_skill(db, skill_id)
        _check_owner_or_admin(skill, current_user)
        _validate_file_path(file_path)

        # 检查附件数量限制
        file_count: int = (await db.execute(
            select(func.count()).select_from(SkillFile).where(SkillFile.skill_id == skill_id),
        )).scalar() or 0
        if file_count >= MAX_FILES_PER_SKILL:
            raise BusinessError(message=f"单技能最多 {MAX_FILES_PER_SKILL} 个附件")

        sf: SkillFile = SkillFile(
            skill_id=skill_id,
            file_type=file_type,
            file_path=file_path,
            file_name=file_name,
            content=content,
            storage_key=storage_key,
            mime_type=mime_type,
            size=size,
        )
        db.add(sf)
        await db.flush()
        return sf

    @staticmethod
    async def delete_file(
        db: AsyncSession, skill_id: UUID, file_id: UUID, current_user: User,
    ) -> None:
        """删除技能附件。"""
        skill: Skill = await SkillService.get_skill(db, skill_id)
        _check_owner_or_admin(skill, current_user)

        result = await db.execute(
            select(SkillFile).where(
                SkillFile.id == file_id, SkillFile.skill_id == skill_id,
            ),
        )
        sf: SkillFile | None = result.scalar_one_or_none()
        if not sf:
            raise NotFoundError("附件不存在")
        await db.delete(sf)
        await db.flush()

    # ── SKILL.md 生成 ─────────────────────────────────────────

    @staticmethod
    def build_skill_md(skill: Skill) -> str:
        """将数据库记录组装为标准 SKILL.md 文件内容（手动拼接 YAML frontmatter）。"""
        lines: list[str] = ["---"]
        lines.append(f"name: {skill.slug}")
        lines.append(f"description: {skill.description}")
        if skill.license:
            lines.append(f"license: {skill.license}")
        if skill.compatibility:
            lines.append(f"compatibility: {skill.compatibility}")
        if skill.allowed_tools:
            lines.append(f"allowed-tools: {skill.allowed_tools}")

        # metadata 子字段
        metadata_lines: list[str] = []
        if skill.category:
            metadata_lines.append(f"  category: {skill.category}")
        if skill.tags:
            metadata_lines.append(f"  tags: {','.join(skill.tags)}")
        if skill.version != "0.1.0":
            metadata_lines.append(f'  version: "{skill.version}"')
        if metadata_lines:
            lines.append("metadata:")
            lines.extend(metadata_lines)

        lines.append("---")
        lines.append("")
        lines.append(skill.content)
        return "\n".join(lines)

    @staticmethod
    async def build_skill_zip(skill: Skill) -> bytes:
        """将技能打包为标准目录结构的 zip 文件。"""
        buf: io.BytesIO = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            # SKILL.md
            skill_md: str = SkillService.build_skill_md(skill)
            zf.writestr(f"{skill.slug}/SKILL.md", skill_md)

            # 附件（仅文本内容，二进制文件需额外处理）
            for f in skill.files:
                full_path: str = f"{skill.slug}/{f.file_path}"
                if f.content is not None:
                    zf.writestr(full_path, f.content)

        return buf.getvalue()
