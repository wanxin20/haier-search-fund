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
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

import yaml
from unrar.cffi.rarfile import BadRarFile, RarFile

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.errors import (
    BusinessError, ConflictError, ForbiddenError, NotFoundError,
)
from apps.server.models.enums import ReviewStatus, SkillFileType, SkillStatus, SkillVersionStatus, UserRole
from apps.server.models.skill import Skill, SkillCategory, SkillFile, SkillInstallation, SkillReview, SkillVersion, SkillVersionFile
from apps.server.models.user import User

logger = logging.getLogger(__name__)

# ── slug 格式校验（a-z0-9 + 连字符 + 下划线，1-64 字符；不能以分隔符开头或结尾） ──
_SLUG_PATTERN: re.Pattern[str] = re.compile(r"^[a-z0-9]([a-z0-9_-]*[a-z0-9])?$")

# ── 附件路径允许的前缀 ──
_ALLOWED_PATH_PREFIXES: tuple[str, ...] = ("scripts/", "references/", "assets/")

# ── 限制常量 ──
MAX_CONTENT_LENGTH: int = 50000    # SKILL.md body 最大字符数
MAX_FILES_PER_SKILL: int = 20     # 单技能最多附件数
MAX_TEXT_FILE_SIZE: int = 1048576  # 文本附件最大 1MB
DEFAULT_CATEGORY_SORT_BASE: int = 99  # 分类缺失时用作 sort_order 基数（对齐 other 分类）


def _normalize_slug(slug: str) -> str:
    """规范化技能标识：去空白 + 大写转小写。"""
    return slug.strip().lower()


def _validate_slug(slug: str) -> None:
    """校验技能标识是否符合命名规范。"""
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
            message="技能标识(slug)仅允许小写字母、数字、连字符、下划线，不能以连字符或下划线开头或结尾",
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


def _parse_version_tuple(ver: str) -> tuple[int, ...]:
    """将语义化版本号字符串解析为可比较的整数元组。

    支持 x.y.z 格式，非数字部分忽略。
    例如: "1.2.3" → (1, 2, 3), "0.1.0" → (0, 1, 0)
    """
    parts: list[int] = []
    for seg in ver.split("."):
        digits: str = ""
        for ch in seg:
            if ch.isdigit():
                digits += ch
            else:
                break
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def _validate_version_upgrade(current: str, new: str) -> None:
    """校验新版本号严格大于当前版本号。"""
    try:
        cur_tuple: tuple[int, ...] = _parse_version_tuple(current)
        new_tuple: tuple[int, ...] = _parse_version_tuple(new)
    except (ValueError, TypeError):
        raise BusinessError(message=f"版本号格式不合法: {new}，请使用语义化版本如 1.0.0")
    if new_tuple <= cur_tuple:
        raise BusinessError(
            message=f"新版本号 {new} 须大于当前版本 {current}",
        )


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
        keyword: str | None = None,
    ) -> tuple[list[Skill], int]:
        """查询技能列表，支持状态、分类、作者、名称/标识关键字过滤。"""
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
        if keyword:
            kw = f"%{keyword.strip()}%"
            cond = or_(Skill.name.ilike(kw), Skill.slug.ilike(kw))
            q = q.where(cond)
            count_q = count_q.where(cond)
        total: int = (await db.execute(count_q)).scalar() or 0
        result = await db.execute(
            q.offset(offset).limit(limit).order_by(
                Skill.sort_order.asc(), Skill.created_at.desc(),
            ),
        )
        return list(result.scalars().all()), total

    # ── 排序权重计算 ──────────────────────────────────────────

    @staticmethod
    async def _calc_default_sort_order(
        db: AsyncSession, category: str | None, exclude_skill_id: UUID | None = None,
    ) -> int:
        """计算新建/切换分类时的默认 sort_order。

        规则：
          - 若该分类下已有（其它）技能 → MAX(sort_order) + 1
          - 否则 → skill_categories.sort_order * 10000 + 1（分类不存在时按 DEFAULT_CATEGORY_SORT_BASE 计）

        update_skill 切换分类时须传入 exclude_skill_id 排除自身，
        否则 autoflush 可能让当前（已被 Python 侧改到新分类但旧 sort_order）的行影响 MAX。
        """
        max_q = select(func.max(Skill.sort_order)).where(Skill.category == category)
        if exclude_skill_id is not None:
            max_q = max_q.where(Skill.id != exclude_skill_id)
        max_sort: int | None = (await db.execute(max_q)).scalar()
        if max_sort is not None:
            return int(max_sort) + 1

        cat_sort: int | None = None
        if category:
            cat_sort = (await db.execute(
                select(SkillCategory.sort_order).where(SkillCategory.code == category),
            )).scalar()
        base: int = int(cat_sort) if cat_sort is not None else DEFAULT_CATEGORY_SORT_BASE
        return base * 10000 + 1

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
        sort_order: int | None = None,
    ) -> Skill:
        """创建技能（草稿状态）。content 非空时标记待生成时间线。

        sort_order 未显式传入时按分类规则自动计算。
        """
        slug = _normalize_slug(slug)
        _validate_slug(slug)
        if len(content) > MAX_CONTENT_LENGTH:
            raise BusinessError(message=f"技能内容超过最大长度 {MAX_CONTENT_LENGTH} 字符")

        if sort_order is None:
            sort_order = await SkillService._calc_default_sort_order(db, category)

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
            sort_order=sort_order,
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
        sort_order: int | None = None,
        workflow_timeline: list[dict[str, Any]] | None = None,
    ) -> Skill:
        """更新技能字段（仅作者或管理员可操作）。

        当 content 变更时标记需要后台重新生成时间线；
        当显式传入 workflow_timeline 时直接覆盖（手动编辑场景）。
        切换 category 时若未显式传 sort_order，会按新分类规则重算，避免技能停留在旧分类排序区间。
        """
        skill: Skill = await SkillService.get_skill(db, skill_id)
        _check_owner_or_admin(skill, current_user)

        content_changed: bool = False
        category_changed: bool = False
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
            category_changed = category != skill.category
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
        if sort_order is not None:
            skill.sort_order = sort_order
        elif category_changed:
            skill.sort_order = await SkillService._calc_default_sort_order(
                db, skill.category, exclude_skill_id=skill.id,
            )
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

        使用 PyYAML 支持完整 YAML 语法，包括 `>` 折叠、`|` 字面等多行块标量。
        顶级 value 统一 strip 两端空白；metadata 子字段强制转为字符串，
        以便上层 `meta.get(...)` 按字符串消费。
        返回 (frontmatter_dict, body_content)。
        """
        text = text.lstrip("\ufeff")
        if not text.startswith("---"):
            raise BusinessError(message="SKILL.md 缺少 frontmatter（需以 --- 开头）")

        parts: list[str] = text.split("---", 2)
        if len(parts) < 3:
            raise BusinessError(message="SKILL.md frontmatter 格式不完整（缺少结束 ---）")

        fm_text: str = parts[1]
        body: str = parts[2].strip()

        try:
            raw: Any = yaml.safe_load(fm_text) or {}
        except yaml.YAMLError as exc:
            raise BusinessError(message=f"SKILL.md frontmatter YAML 解析失败: {exc}")
        if not isinstance(raw, dict):
            raise BusinessError(message="SKILL.md frontmatter 必须为键值对结构")

        result: dict[str, Any] = {}
        for k, v in raw.items():
            key: str = str(k).strip()
            if key == "metadata" and isinstance(v, dict):
                result["metadata"] = {str(mk).strip(): str(mv).strip() for mk, mv in v.items()}
            elif isinstance(v, str):
                result[key] = v.strip()
            elif v is None:
                result[key] = ""
            else:
                result[key] = v

        return result, body

    @staticmethod
    def _detect_file_type(file_path: str) -> str:
        """根据文件路径前缀推断附件类型。"""
        if file_path.startswith("scripts/"):
            return SkillFileType.SCRIPT
        if file_path.startswith("references/"):
            return SkillFileType.REFERENCE
        return SkillFileType.ASSET

    # ── 压缩包处理公共方法 ─────────────────────────────────────

    @staticmethod
    def _extract_archive(file_bytes: bytes, filename: str) -> dict[str, bytes]:
        """从 zip/rar 压缩包提取所有文件，返回 {相对路径: 文件内容}。"""
        lower_name: str = filename.lower()
        is_rar: bool = lower_name.endswith(".rar")
        is_zip: bool = lower_name.endswith(".zip")
        if not is_rar and not is_zip:
            raise BusinessError(message="仅支持 .zip 或 .rar 格式的压缩包")

        extracted: dict[str, bytes] = {}

        if is_zip:
            try:
                with zipfile.ZipFile(io.BytesIO(file_bytes), "r") as zf:
                    for info in zf.infolist():
                        if info.is_dir():
                            continue
                        # 跳过 .pyc 文件和 __pycache__ 目录，避免导入编译缓存
                        if info.filename.endswith(".pyc") or "/__pycache__/" in info.filename or info.filename.startswith("__pycache__/"):
                            continue
                        extracted[info.filename] = zf.read(info.filename)
            except zipfile.BadZipFile:
                raise BusinessError(message="无效的 zip 文件，无法解压")
        else:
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
                    # 跳过 .pyc 文件和 __pycache__ 目录，避免导入编译缓存
                    if info.filename.endswith(".pyc") or "/__pycache__/" in info.filename or info.filename.startswith("__pycache__/"):
                        continue
                    extracted[info.filename] = rf.read(info.filename)
            except BadRarFile:
                raise BusinessError(message="无效的 rar 文件，无法解压")
            finally:
                if tmp_path and os.path.exists(tmp_path):
                    os.remove(tmp_path)

        if not extracted:
            raise BusinessError(message="压缩包为空，未找到任何文件")
        return extracted

    @staticmethod
    def _find_skill_md(extracted: dict[str, bytes]) -> tuple[str, str]:
        """在解压结果中查找 SKILL.md，返回 (skill_md_path, root_prefix)。"""
        for path in extracted:
            normalized: str = path.replace("\\", "/")
            parts: list[str] = normalized.split("/")
            if parts[-1].lower() == "skill.md":
                root_prefix: str = ""
                if len(parts) > 1:
                    root_prefix = "/".join(parts[:-1]) + "/"
                return path, root_prefix
        raise BusinessError(
            message="压缩包中未找到 SKILL.md 文件（需放在根目录或一级子目录下）",
        )

    @staticmethod
    def _import_files(
        db: AsyncSession,
        model_class: type,
        parent_field: str,
        parent_id: UUID,
        extracted: dict[str, bytes],
        skill_md_path: str,
        root_prefix: str,
    ) -> int:
        """从解压结果中导入附件，返回导入数量。

        通用方法，同时服务于 skill_files 和 skill_version_files 两张表。

        Args:
            model_class: ORM 模型类（SkillFile 或 SkillVersionFile）
            parent_field: 外键字段名（"skill_id" 或 "version_id"）
            parent_id: 外键值
        """
        file_count: int = 0
        for raw_path, content_bytes in extracted.items():
            normalized_path: str = raw_path.replace("\\", "/")
            if normalized_path == skill_md_path.replace("\\", "/"):
                continue
            rel_path: str = normalized_path
            if root_prefix and normalized_path.startswith(root_prefix):
                rel_path = normalized_path[len(root_prefix):]
            if not rel_path:
                continue
            if not any(rel_path.startswith(p) for p in _ALLOWED_PATH_PREFIXES):
                continue
            if file_count >= MAX_FILES_PER_SKILL:
                logger.warning("附件数量超过限制 %d，跳过剩余文件", MAX_FILES_PER_SKILL)
                break
            file_name: str = rel_path.split("/")[-1]
            file_type: str = SkillService._detect_file_type(rel_path)
            mime, _ = mimetypes.guess_type(file_name)
            text_content: str | None = None
            try:
                decoded: str = content_bytes.decode("utf-8")
                if len(decoded) <= MAX_TEXT_FILE_SIZE:
                    text_content = decoded
            except UnicodeDecodeError:
                pass
            record = model_class(
                **{parent_field: parent_id},
                file_type=file_type,
                file_path=rel_path,
                file_name=file_name,
                content=text_content,
                mime_type=mime,
                size=len(content_bytes),
            )
            db.add(record)
            file_count += 1
        return file_count

    # ── 压缩包导入 ─────────────────────────────────────────────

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
        extracted: dict[str, bytes] = SkillService._extract_archive(file_bytes, filename)
        skill_md_path, root_prefix = SkillService._find_skill_md(extracted)

        # ── 解析 SKILL.md ──
        try:
            skill_md_text: str = extracted[skill_md_path].decode("utf-8")
        except UnicodeDecodeError:
            raise BusinessError(message="SKILL.md 文件编码错误，请使用 UTF-8 编码")

        fm, body = SkillService._parse_frontmatter(skill_md_text)

        # 从 frontmatter 提取字段
        slug: str = _normalize_slug(fm.get("name", ""))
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
        sort_order: int = await SkillService._calc_default_sort_order(db, category)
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
            sort_order=sort_order,
        )
        db.add(skill)
        await db.flush()

        # ── 提取附件文件 ──
        file_count: int = SkillService._import_files(
            db, SkillFile, "skill_id", skill.id, extracted, skill_md_path, root_prefix,
        )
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

    # ── 版本更新（带审核） ───────────────────────────────────────

    @staticmethod
    async def _get_pending_version(
        db: AsyncSession, skill_id: UUID, version_id: UUID,
    ) -> SkillVersion:
        """查询指定技能的 PENDING 版本，不存在则抛出 NotFoundError。"""
        result = await db.execute(
            select(SkillVersion).where(
                SkillVersion.id == version_id,
                SkillVersion.skill_id == skill_id,
                SkillVersion.status == SkillVersionStatus.PENDING,
            ),
        )
        pending: SkillVersion | None = result.scalar_one_or_none()
        if not pending:
            raise NotFoundError("待审核版本不存在")
        return pending

    @staticmethod
    async def upload_new_version(
        db: AsyncSession,
        skill_id: UUID,
        current_user: User,
        file_bytes: bytes,
        filename: str,
    ) -> SkillVersion:
        """上传新版本压缩包，创建 PENDING 版本记录。不修改 skills 主表。

        校验：技能状态为 PUBLISHED、无其他 PENDING 版本、slug 一致、版本号递增。
        """
        skill: Skill = await SkillService.get_skill(db, skill_id)
        _check_owner_or_admin(skill, current_user)

        if skill.status != SkillStatus.PUBLISHED:
            raise BusinessError(message="只有已发布状态的技能可以上传新版本")

        # 检查是否已有 PENDING 版本
        existing_pending = await db.execute(
            select(SkillVersion).where(
                SkillVersion.skill_id == skill_id,
                SkillVersion.status == SkillVersionStatus.PENDING,
            ),
        )
        if existing_pending.scalar_one_or_none():
            raise ConflictError(message="该技能已有待审核的新版本，请先撤回或等待审核完成")

        # 解压并解析
        extracted: dict[str, bytes] = SkillService._extract_archive(file_bytes, filename)
        skill_md_path, root_prefix = SkillService._find_skill_md(extracted)

        try:
            skill_md_text: str = extracted[skill_md_path].decode("utf-8")
        except UnicodeDecodeError:
            raise BusinessError(message="SKILL.md 文件编码错误，请使用 UTF-8 编码")

        fm, body = SkillService._parse_frontmatter(skill_md_text)

        # 校验 slug 一致
        slug: str = _normalize_slug(fm.get("name", ""))
        if not slug:
            raise BusinessError(message="SKILL.md frontmatter 缺少 name 字段（技能标识）")
        if slug != skill.slug:
            raise BusinessError(
                message=f"技能标识不匹配: 压缩包中为 {slug}，当前技能为 {skill.slug}，标识不允许修改",
            )

        # 解析 metadata
        meta: dict[str, str] = fm.get("metadata", {})
        new_version: str = meta.get("version", "").strip().strip('"').strip("'")
        if not new_version:
            raise BusinessError(message="SKILL.md frontmatter metadata 缺少 version 字段")

        # 校验版本号递增
        _validate_version_upgrade(skill.version, new_version)

        if len(body) > MAX_CONTENT_LENGTH:
            raise BusinessError(message=f"技能内容超过最大长度 {MAX_CONTENT_LENGTH} 字符")

        # 创建 PENDING 版本记录
        tags_str: str = meta.get("tags", "")
        sv: SkillVersion = SkillVersion(
            skill_id=skill.id,
            version=new_version,
            content=body,
            description=fm.get("description", ""),
            license=fm.get("license") or None,
            compatibility=fm.get("compatibility") or None,
            allowed_tools=fm.get("allowed-tools") or None,
            category=meta.get("category") or None,
            tags=[t.strip() for t in tags_str.split(",") if t.strip()] if tags_str else [],
            status=SkillVersionStatus.PENDING,
        )
        db.add(sv)
        await db.flush()

        # 导入附件到 skill_version_files
        file_count: int = SkillService._import_files(
            db, SkillVersionFile, "version_id", sv.id, extracted, skill_md_path, root_prefix,
        )
        await db.flush()
        await db.refresh(sv, ["files"])

        logger.info(
            "新版本已提交审核: slug=%s, version=%s, 附件数=%d",
            skill.slug, new_version, file_count,
        )
        return sv

    @staticmethod
    async def approve_version(
        db: AsyncSession,
        skill_id: UUID,
        version_id: UUID,
        reviewer_id: UUID,
        comment: str | None = None,
    ) -> Skill:
        """审核通过待审核版本，执行版本切换。

        1. 快照当前版本为 ARCHIVED（含附件复制到 skill_version_files）
        2. 用 PENDING 版本数据覆盖 skills 主表
        3. 用 PENDING 版本附件替换 skill_files
        4. 将 PENDING 记录标记为 ARCHIVED
        5. 清空时间线，标记重新生成
        """
        skill: Skill = await SkillService.get_skill(db, skill_id)
        pending: SkillVersion = await SkillService._get_pending_version(db, skill_id, version_id)
        previous_version: str = skill.version  # 提前记录，后续 skill.version 会被 pending 覆盖

        # ── 1. 快照当前版本（幂等：同 (skill_id, version) 已存在则跳过） ──
        # 回退后再 approve 新版本时，当前版本可能已作为 ARCHIVED 存在于 skill_versions
        # 中，避免触发 UNIQUE(skill_id, version) 冲突
        existing_stmt = select(SkillVersion).where(
            SkillVersion.skill_id == skill.id,
            SkillVersion.version == skill.version,
        )
        existing_result = await db.execute(existing_stmt)
        existing_snapshot: SkillVersion | None = existing_result.scalar_one_or_none()
        if existing_snapshot is None:
            snapshot_time = skill.updated_at
            archived: SkillVersion = SkillVersion(
                skill_id=skill.id,
                version=skill.version,
                content=skill.content,
                description=skill.description,
                license=skill.license,
                compatibility=skill.compatibility,
                allowed_tools=skill.allowed_tools,
                category=skill.category,
                tags=skill.tags,
                workflow_timeline=skill.workflow_timeline,
                status=SkillVersionStatus.ARCHIVED,
                published_at=snapshot_time,
            )
            db.add(archived)
            await db.flush()

            for f in skill.files:
                db.add(SkillVersionFile(
                    version_id=archived.id,
                    file_type=f.file_type,
                    file_path=f.file_path,
                    file_name=f.file_name,
                    content=f.content,
                    storage_key=f.storage_key,
                    mime_type=f.mime_type,
                    size=f.size,
                ))

        # ── 2. 覆盖 skills 主表 ──
        skill.version = pending.version
        skill.content = pending.content
        skill.description = pending.description
        skill.license = pending.license
        skill.compatibility = pending.compatibility
        skill.allowed_tools = pending.allowed_tools
        skill.category = pending.category or skill.category
        skill.tags = pending.tags or skill.tags
        skill.workflow_timeline = []  # 清空，后台重新生成

        # ── 3. 替换 skill_files ──
        await db.execute(delete(SkillFile).where(SkillFile.skill_id == skill.id))

        # PENDING 版本附件复制到 skill_files
        for vf in pending.files:
            sf: SkillFile = SkillFile(
                skill_id=skill.id,
                file_type=vf.file_type,
                file_path=vf.file_path,
                file_name=vf.file_name,
                content=vf.content,
                storage_key=vf.storage_key,
                mime_type=vf.mime_type,
                size=vf.size,
            )
            db.add(sf)

        # ── 4. 将 PENDING 记录标记为 ARCHIVED ──
        now: datetime = datetime.now(timezone.utc)
        pending.status = SkillVersionStatus.ARCHIVED
        pending.reviewer_id = reviewer_id
        pending.review_comment = comment
        pending.reviewed_at = now
        pending.published_at = now

        # 保留 PENDING 版本附件在 skill_version_files 中作为历史记录

        await db.flush()
        await db.refresh(skill, ["files", "updated_at"])

        logger.info(
            "版本审核通过: slug=%s, %s → %s",
            skill.slug, previous_version, pending.version,
        )
        skill._need_timeline = bool(skill.content and skill.content.strip())  # type: ignore[attr-defined]
        return skill

    @staticmethod
    async def restore_version(
        db: AsyncSession,
        skill_id: UUID,
        version_id: UUID,
        operator_id: UUID,
    ) -> Skill:
        """回退到历史版本 — 用目标 ARCHIVED 版本数据覆盖当前 skills 主表和附件。

        约束：
        - 目标版本必须是 ARCHIVED 状态（PENDING/REJECTED 不允许作为回退目标）
        - 目标版本号不能等于当前版本号
        流程：
        1. 若当前版本在 skill_versions 中无快照（极少数情况：从未 approve 过），则补一条 ARCHIVED 快照
        2. 用目标版本数据覆盖 skills 主表
        3. 替换 skill_files 为目标版本附件
        4. 清空 workflow_timeline，标记后台重新生成
        目标版本自身不修改（保留原始审核信息）。
        """
        skill: Skill = await SkillService.get_skill(db, skill_id)
        target: SkillVersion = await SkillService.get_version(db, skill_id, version_id)

        if target.status != SkillVersionStatus.ARCHIVED:
            raise BusinessError(
                code="INVALID_RESTORE_TARGET",
                message="仅可回退到历史版本（archived），待审核或已驳回版本不可作为回退目标",
            )
        if target.version == skill.version:
            raise BusinessError(
                code="ALREADY_CURRENT_VERSION",
                message="目标版本已是当前版本，无需回退",
            )

        previous_version: str = skill.version

        # ── 1. 确保当前版本存在快照（幂等） ──
        existing_stmt = select(SkillVersion).where(
            SkillVersion.skill_id == skill.id,
            SkillVersion.version == skill.version,
        )
        existing_result = await db.execute(existing_stmt)
        existing_snapshot: SkillVersion | None = existing_result.scalar_one_or_none()
        if existing_snapshot is None:
            snapshot: SkillVersion = SkillVersion(
                skill_id=skill.id,
                version=skill.version,
                content=skill.content,
                description=skill.description,
                license=skill.license,
                compatibility=skill.compatibility,
                allowed_tools=skill.allowed_tools,
                category=skill.category,
                tags=skill.tags,
                workflow_timeline=skill.workflow_timeline,
                status=SkillVersionStatus.ARCHIVED,
                published_at=skill.updated_at,
            )
            db.add(snapshot)
            await db.flush()
            for f in skill.files:
                db.add(SkillVersionFile(
                    version_id=snapshot.id,
                    file_type=f.file_type,
                    file_path=f.file_path,
                    file_name=f.file_name,
                    content=f.content,
                    storage_key=f.storage_key,
                    mime_type=f.mime_type,
                    size=f.size,
                ))

        # ── 2. 覆盖 skills 主表 ──
        skill.version = target.version
        skill.content = target.content
        skill.description = target.description
        skill.license = target.license
        skill.compatibility = target.compatibility
        skill.allowed_tools = target.allowed_tools
        skill.category = target.category or skill.category
        skill.tags = target.tags or skill.tags
        skill.workflow_timeline = []  # 清空，后台重新生成

        # ── 3. 替换 skill_files ──
        await db.execute(delete(SkillFile).where(SkillFile.skill_id == skill.id))
        for vf in target.files:
            db.add(SkillFile(
                skill_id=skill.id,
                file_type=vf.file_type,
                file_path=vf.file_path,
                file_name=vf.file_name,
                content=vf.content,
                storage_key=vf.storage_key,
                mime_type=vf.mime_type,
                size=vf.size,
            ))

        await db.flush()
        await db.refresh(skill, ["files", "updated_at"])

        logger.info(
            "版本回退: slug=%s, %s → %s (操作人=%s)",
            skill.slug, previous_version, target.version, operator_id,
        )
        skill._need_timeline = bool(skill.content and skill.content.strip())  # type: ignore[attr-defined]
        return skill

    @staticmethod
    async def reject_version(
        db: AsyncSession,
        skill_id: UUID,
        version_id: UUID,
        reviewer_id: UUID,
        comment: str | None = None,
    ) -> SkillVersion:
        """驳回待审核版本。保留记录供作者查看。"""
        pending: SkillVersion = await SkillService._get_pending_version(db, skill_id, version_id)

        pending.status = SkillVersionStatus.REJECTED
        pending.reviewer_id = reviewer_id
        pending.review_comment = comment
        pending.reviewed_at = datetime.now(timezone.utc)
        await db.flush()
        logger.info("版本已驳回: skill_id=%s, version=%s", skill_id, pending.version)
        return pending

    @staticmethod
    async def withdraw_version(
        db: AsyncSession,
        skill_id: UUID,
        version_id: UUID,
        current_user: User,
    ) -> None:
        """作者撤回待审核版本，删除 PENDING 记录及其附件。"""
        skill: Skill = await SkillService.get_skill(db, skill_id)
        _check_owner_or_admin(skill, current_user)
        pending: SkillVersion = await SkillService._get_pending_version(db, skill_id, version_id)
        await db.delete(pending)  # CASCADE 删除关联的 skill_version_files
        await db.flush()
        logger.info("版本已撤回: skill_id=%s, version=%s", skill_id, pending.version)

    # ── 版本历史查询 ─────────────────────────────────────────

    @staticmethod
    async def list_pending_version_skills(
        db: AsyncSession,
    ) -> list[dict[str, Any]]:
        """查询所有含 PENDING 版本的已发布技能，返回技能基本信息 + 待审核版本摘要。"""
        stmt = (
            select(
                Skill.id,
                Skill.name,
                Skill.slug,
                Skill.version,
                Skill.category,
                Skill.author_id,
                SkillVersion.id.label("pending_version_id"),
                SkillVersion.version.label("pending_version"),
                SkillVersion.created_at.label("pending_created_at"),
            )
            .join(SkillVersion, SkillVersion.skill_id == Skill.id)
            .where(
                Skill.status == SkillStatus.PUBLISHED,
                SkillVersion.status == SkillVersionStatus.PENDING,
            )
            .order_by(SkillVersion.created_at.desc())
        )
        result = await db.execute(stmt)
        return [row._asdict() for row in result.all()]

    @staticmethod
    async def list_versions(
        db: AsyncSession, skill_id: UUID,
    ) -> list[SkillVersion]:
        """查询技能版本列表（按语义化版本号降序，包含所有状态）。

        回退操作会让 created_at 与版本号顺序脱钩，故以版本号为唯一排序依据，
        created_at 作为次级排序键（同版本号时新记录在前）。
        调用方需自行验证 skill_id 存在性。
        """
        result = await db.execute(
            select(SkillVersion).where(SkillVersion.skill_id == skill_id),
        )
        versions: list[SkillVersion] = list(result.scalars().all())
        versions.sort(
            key=lambda v: (
                _parse_version_tuple(v.version),
                v.created_at or datetime.min.replace(tzinfo=timezone.utc),
            ),
            reverse=True,
        )
        return versions

    @staticmethod
    async def get_version(
        db: AsyncSession, skill_id: UUID, version_id: UUID,
    ) -> SkillVersion:
        """获取指定版本详情（含附件）。"""
        result = await db.execute(
            select(SkillVersion).where(
                SkillVersion.id == version_id,
                SkillVersion.skill_id == skill_id,
            ),
        )
        sv: SkillVersion | None = result.scalar_one_or_none()
        if not sv:
            raise NotFoundError("版本不存在")
        return sv
