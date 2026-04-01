"""技能生命周期管理服务 — Agent Skills 标准格式。

管理技能的创建、编辑、提交审核、审核、发布、下架、安装、下载全流程。
技能内容为 Markdown 提示词模板（SKILL.md），无需代码安全扫描。
"""

from __future__ import annotations

import io
import logging
import mimetypes
import os
import posixpath
import re
import tempfile
import zipfile
from typing import Any
from uuid import UUID

from unrar.cffi.rarfile import BadRarFile, RarFile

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
        """创建技能（草稿状态）。content 非空时标记待生成时间线。"""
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
        # 标记需要后台生成时间线（由 Router 层发起后台任务）
        skill._need_timeline = bool(content and content.strip())  # type: ignore[attr-defined]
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
        workflow_timeline: list[dict[str, Any]] | None = None,
    ) -> Skill:
        """更新技能字段（仅作者或管理员可操作）。

        当 content 变更时标记需要后台重新生成时间线；
        当显式传入 workflow_timeline 时直接覆盖（手动编辑场景）。
        """
        skill: Skill = await SkillService.get_skill(db, skill_id)
        _check_owner_or_admin(skill, current_user)

        content_changed: bool = False
        if name is not None:
            skill.name = name
        if description is not None:
            skill.description = description
        if content is not None:
            if len(content) > MAX_CONTENT_LENGTH:
                raise BusinessError(message=f"技能内容超过最大长度 {MAX_CONTENT_LENGTH} 字符")
            content_changed = content != skill.content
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
        # 手动编辑时间线：直接写入，不触发 AI 重新生成
        if workflow_timeline is not None:
            skill.workflow_timeline = workflow_timeline
            content_changed = False  # 手动编辑优先，不再自动覆盖
        await db.flush()
        # 标记是否需要后台重新生成时间线（content 变更 且 未手动传入 timeline）
        skill._need_timeline = content_changed  # type: ignore[attr-defined]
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

    # ── 压缩包导入 ─────────────────────────────────────────────

    @staticmethod
    def _parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
        """解析 SKILL.md 的 YAML frontmatter 和 body 内容。

        仅处理已知字段，不依赖 PyYAML 库。
        返回 (frontmatter_dict, body_content)。
        """
        text = text.lstrip("\ufeff")  # 去除 BOM
        if not text.startswith("---"):
            raise BusinessError(message="SKILL.md 缺少 frontmatter（需以 --- 开头）")

        # 分割 frontmatter 和 body
        parts: list[str] = text.split("---", 2)
        if len(parts) < 3:
            raise BusinessError(message="SKILL.md frontmatter 格式不完整（缺少结束 ---）")

        fm_text: str = parts[1].strip()
        body: str = parts[2].strip()

        # 逐行解析 frontmatter
        result: dict[str, Any] = {}
        metadata: dict[str, str] = {}
        in_metadata: bool = False

        for line in fm_text.splitlines():
            stripped: str = line.strip()
            if not stripped:
                continue

            # 检测 metadata 子块
            if stripped == "metadata:":
                in_metadata = True
                continue

            if in_metadata and line.startswith("  "):
                # metadata 子字段
                key_val: str = stripped
                if ":" in key_val:
                    k, v = key_val.split(":", 1)
                    metadata[k.strip()] = v.strip().strip('"').strip("'")
                continue
            else:
                in_metadata = False

            # 顶级字段
            if ":" in stripped:
                k, v = stripped.split(":", 1)
                result[k.strip()] = v.strip()

        if metadata:
            result["metadata"] = metadata
        return result, body

    @staticmethod
    def _detect_file_type(file_path: str) -> str:
        """根据文件路径前缀推断附件类型。"""
        if file_path.startswith("scripts/"):
            return SkillFileType.SCRIPT
        if file_path.startswith("references/"):
            return SkillFileType.REFERENCE
        return SkillFileType.ASSET

    @staticmethod
    async def import_from_archive(
        db: AsyncSession,
        author_id: UUID,
        file_bytes: bytes,
        filename: str,
    ) -> Skill:
        """从标准格式压缩包（zip/rar）导入技能。

        解析 SKILL.md frontmatter + body，提取 scripts/references/assets 附件，
        创建技能记录（草稿状态）。slug 已存在则报错。

        Args:
            db: 数据库会话
            author_id: 上传用户 ID
            file_bytes: 压缩包二进制内容
            filename: 上传文件名，用于判断格式

        Returns:
            创建的 Skill ORM 对象
        """
        lower_name: str = filename.lower()
        is_rar: bool = lower_name.endswith(".rar")
        is_zip: bool = lower_name.endswith(".zip")
        if not is_rar and not is_zip:
            raise BusinessError(message="仅支持 .zip 或 .rar 格式的压缩包")

        # ── 解压并收集文件 ──
        extracted: dict[str, bytes] = {}  # 相对路径 → 文件内容

        if is_zip:
            try:
                with zipfile.ZipFile(io.BytesIO(file_bytes), "r") as zf:
                    for info in zf.infolist():
                        if info.is_dir():
                            continue
                        extracted[info.filename] = zf.read(info.filename)
            except zipfile.BadZipFile:
                raise BusinessError(message="无效的 zip 文件，无法解压")
        else:
            # RAR 格式：写入临时文件后用 unrar2-cffi 解压（内置原生库，无需系统 unrar）
            tmp_path: str = ""
            try:
                with tempfile.NamedTemporaryFile(
                    suffix=".rar", delete=False,
                ) as tmp:
                    tmp.write(file_bytes)
                    tmp_path = tmp.name
                rf = RarFile(tmp_path)
                for info in rf.infolist():
                    if info.is_dir():
                        continue
                    extracted[info.filename] = rf.read(info.filename)
            except BadRarFile:
                raise BusinessError(message="无效的 rar 文件，无法解压")
            finally:
                if tmp_path and os.path.exists(tmp_path):
                    os.remove(tmp_path)

        if not extracted:
            raise BusinessError(message="压缩包为空，未找到任何文件")

        # ── 查找 SKILL.md（支持任意深度，以 SKILL.md 所在目录为根） ──
        skill_md_path: str | None = None
        root_prefix: str = ""
        for path in extracted:
            # 标准化路径分隔符
            normalized: str = path.replace("\\", "/")
            parts: list[str] = normalized.split("/")
            base_name: str = parts[-1].lower()
            if base_name == "skill.md":
                skill_md_path = path
                # 如果在子目录中（如 slug/SKILL.md），记录前缀用于剥离
                if len(parts) > 1:
                    root_prefix = "/".join(parts[:-1]) + "/"
                break

        if not skill_md_path:
            raise BusinessError(
                message="压缩包中未找到 SKILL.md 文件（需放在根目录或一级子目录下）",
            )

        # ── 解析 SKILL.md ──
        try:
            skill_md_text: str = extracted[skill_md_path].decode("utf-8")
        except UnicodeDecodeError:
            raise BusinessError(message="SKILL.md 文件编码错误，请使用 UTF-8 编码")

        fm, body = SkillService._parse_frontmatter(skill_md_text)

        # 从 frontmatter 提取字段
        slug: str = fm.get("name", "").strip()
        if not slug:
            raise BusinessError(message="SKILL.md frontmatter 缺少 name 字段（技能标识）")
        _validate_slug(slug)

        description: str = fm.get("description", "")
        license_: str | None = fm.get("license") or None
        compatibility: str | None = fm.get("compatibility") or None
        allowed_tools: str | None = fm.get("allowed-tools") or None

        # metadata 子字段
        meta: dict[str, str] = fm.get("metadata", {})
        category: str | None = meta.get("category") or None
        tags_str: str = meta.get("tags", "")
        tags: list[str] = [t.strip() for t in tags_str.split(",") if t.strip()] if tags_str else []
        version: str = meta.get("version", "0.1.0")

        # ── 检查 slug 唯一性 ──
        existing = await db.execute(select(Skill).where(Skill.slug == slug))
        if existing.scalar_one_or_none():
            raise ConflictError(message=f"技能 {slug} 已存在")

        if len(body) > MAX_CONTENT_LENGTH:
            raise BusinessError(message=f"技能内容超过最大长度 {MAX_CONTENT_LENGTH} 字符")

        # ── 用 slug 作为展示名（用户可后续修改） ──
        skill: Skill = Skill(
            name=slug,
            slug=slug,
            description=description,
            content=body,
            author_id=author_id,
            category=category,
            tags=tags,
            version=version,
            license=license_,
            compatibility=compatibility,
            allowed_tools=allowed_tools,
        )
        db.add(skill)
        await db.flush()

        # ── 提取附件文件 ──
        file_count: int = 0
        for raw_path, content_bytes in extracted.items():
            normalized_path: str = raw_path.replace("\\", "/")
            # 跳过 SKILL.md 本身
            if normalized_path == skill_md_path.replace("\\", "/"):
                continue

            # 剥离根目录前缀（如 slug/ ）
            rel_path: str = normalized_path
            if root_prefix and normalized_path.startswith(root_prefix):
                rel_path = normalized_path[len(root_prefix):]

            if not rel_path:
                continue

            # 仅接受 scripts/ references/ assets/ 下的文件
            if not any(rel_path.startswith(p) for p in _ALLOWED_PATH_PREFIXES):
                logger.debug("跳过不在允许目录下的文件: %s", rel_path)
                continue

            if file_count >= MAX_FILES_PER_SKILL:
                logger.warning("附件数量超过限制 %d，跳过剩余文件", MAX_FILES_PER_SKILL)
                break

            file_name: str = rel_path.split("/")[-1]
            file_type: str = SkillService._detect_file_type(rel_path)
            mime, _ = mimetypes.guess_type(file_name)

            # 尝试作为文本文件存储
            text_content: str | None = None
            try:
                decoded: str = content_bytes.decode("utf-8")
                if len(decoded) <= MAX_TEXT_FILE_SIZE:
                    text_content = decoded
            except UnicodeDecodeError:
                pass  # 二进制文件，text_content 保持 None

            sf: SkillFile = SkillFile(
                skill_id=skill.id,
                file_type=file_type,
                file_path=rel_path,
                file_name=file_name,
                content=text_content,
                mime_type=mime,
                size=len(content_bytes),
            )
            db.add(sf)
            file_count += 1

        await db.flush()
        logger.info("从压缩包导入技能成功: slug=%s, 附件数=%d", slug, file_count)
        # 标记需要后台生成时间线
        skill._need_timeline = bool(body and body.strip())  # type: ignore[attr-defined]
        return skill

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
