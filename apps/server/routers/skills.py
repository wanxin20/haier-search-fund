"""技能商店路由 — Agent Skills 标准格式。

提供技能 CRUD、生命周期管理（提交/审核/发布/下架）、附件管理、安装、下载等接口。
技能内容为 Markdown 提示词模板（SKILL.md），遵循 https://agentskills.io 规范。
"""

from __future__ import annotations

import logging
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    Query,
    Request,
    UploadFile,
    File as FastAPIFile,
)
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.middleware.rbac import require_role
from apps.server.models.enums import AsyncTaskType, SkillStatus, UserRole
from apps.server.models.skill import Skill, SkillCategory, SkillFile, SkillVersion
from apps.server.models.user import User
from apps.server.middleware.errors import BusinessError, NotFoundError
from apps.server.schemas.common import MessageResponse
from apps.server.dependencies.project_access import check_project_access
from apps.server.schemas.skill import (
    InstallRequest,
    InstallResponse,
    ReviewRequest,
    ReviewResponse,
    SkillCategoriesResponse,
    SkillCategoryCreate,
    SkillCategoryItem,
    SkillCategoryUpdate,
    SkillCreate,
    SkillDetailResponse,
    SkillFileResponse,
    SkillListResponse,
    SkillPreviewResponse,
    SkillResponse,
    SkillReviewItem,
    SkillUpdate,
    VersionReviewRequest,
    SkillVersionDetailResponse,
    SkillVersionFileItem,
    SkillVersionItem,
    SkillVersionListResponse,
    PendingVersionSkillItem,
    PendingVersionSkillListResponse,
)
from apps.server.services.skill_service import SkillService, _check_owner_or_admin
from apps.server.services.task_queue import TaskQueueService
from apps.server.services.timeline_service import extract_timeline
from apps.server.utils.audit import add_audit_log

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/skills", tags=["skills"])


# ── 后台任务入队：时间线生成 ─────────────────────────────────


async def _enqueue_timeline_if_needed(s: Skill, db: AsyncSession) -> None:
    """若技能标记了 _need_timeline，将时间线生成任务写入持久化队列。

    任务与主事务一起 commit，保证原子性：技能数据和任务记录要么同时入库，
    要么同时回滚。Worker 会自动轮询并执行。
    """
    if getattr(s, "_need_timeline", False):
        await TaskQueueService.enqueue(
            db,
            task_type=AsyncTaskType.TIMELINE_GENERATE,
            payload={
                "skill_id": str(s.id),
                "content": s.content,
                "dispatched_at": s.updated_at.isoformat() if s.updated_at else "",
            },
        )


# ── 辅助函数 ──────────────────────────────────────────────────


def _to_skill_response(s: Skill) -> SkillResponse:
    """将 Skill ORM 对象转换为列表项响应 Schema。"""
    return SkillResponse(
        id=str(s.id),
        name=s.name,
        slug=s.slug,
        description=s.description,
        version=s.version,
        author_id=str(s.author_id),
        status=s.status,
        category=s.category,
        tags=s.tags,
        downloads=s.downloads,
        is_public=s.is_public,
        sort_order=s.sort_order,
        created_at=s.created_at.isoformat() if s.created_at else None,
    )


def _to_detail_response(s: Skill) -> SkillDetailResponse:
    """将 Skill ORM 对象转换为详情响应 Schema（含 content、files、reviews）。"""
    return SkillDetailResponse(
        id=str(s.id),
        name=s.name,
        slug=s.slug,
        description=s.description,
        version=s.version,
        author_id=str(s.author_id),
        status=s.status,
        category=s.category,
        tags=s.tags,
        downloads=s.downloads,
        is_public=s.is_public,
        sort_order=s.sort_order,
        created_at=s.created_at.isoformat() if s.created_at else None,
        content=s.content,
        license=s.license,
        compatibility=s.compatibility,
        allowed_tools=s.allowed_tools,
        workflow_timeline=s.workflow_timeline or [],
        files=[
            SkillFileResponse(
                id=str(f.id),
                file_type=f.file_type,
                file_path=f.file_path,
                file_name=f.file_name,
                content=f.content,
                mime_type=f.mime_type,
                size=f.size,
                created_at=f.created_at.isoformat() if f.created_at else None,
            )
            for f in s.files
        ],
        reviews=[
            SkillReviewItem(
                id=str(r.id),
                reviewer_id=str(r.reviewer_id),
                status=r.status,
                comment=r.comment,
                created_at=r.created_at.isoformat() if r.created_at else None,
            )
            for r in s.reviews
        ],
    )


def _to_version_item(v: SkillVersion, current_version: str | None = None) -> SkillVersionItem:
    """将 SkillVersion ORM 对象转换为列表项响应。

    current_version 用于标识列表中哪一条是当前线上版本（版本号匹配）。
    """
    return SkillVersionItem(
        id=str(v.id),
        version=v.version,
        description=v.description,
        status=v.status,
        is_current=bool(current_version) and v.version == current_version,
        file_count=len(v.files),
        reviewer_id=str(v.reviewer_id) if v.reviewer_id else None,
        review_comment=v.review_comment,
        reviewed_at=v.reviewed_at.isoformat() if v.reviewed_at else None,
        published_at=v.published_at.isoformat() if v.published_at else None,
        created_at=v.created_at.isoformat() if v.created_at else None,
    )


def _to_version_detail(sv: SkillVersion) -> SkillVersionDetailResponse:
    """将 SkillVersion ORM 对象转换为详情响应。"""
    return SkillVersionDetailResponse(
        id=str(sv.id),
        skill_id=str(sv.skill_id),
        version=sv.version,
        content=sv.content,
        description=sv.description,
        license=sv.license,
        compatibility=sv.compatibility,
        allowed_tools=sv.allowed_tools,
        category=sv.category,
        tags=sv.tags,
        workflow_timeline=sv.workflow_timeline or [],
        status=sv.status,
        files=[
            SkillVersionFileItem(
                id=str(f.id),
                file_type=f.file_type,
                file_path=f.file_path,
                file_name=f.file_name,
                content=f.content,
                mime_type=f.mime_type,
                size=f.size,
            )
            for f in sv.files
        ],
        reviewer_id=str(sv.reviewer_id) if sv.reviewer_id else None,
        review_comment=sv.review_comment,
        reviewed_at=sv.reviewed_at.isoformat() if sv.reviewed_at else None,
        published_at=sv.published_at.isoformat() if sv.published_at else None,
        created_at=sv.created_at.isoformat() if sv.created_at else None,
    )


# ── 列表类接口（放在参数化路由之前，避免路由冲突） ──────────────


@router.get("/categories")
async def skill_categories(
    include_inactive: bool = Query(False, description="是否包含已禁用的分类"),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillCategoriesResponse:
    """技能分类列表（从数据库动态查询）"""
    q = select(SkillCategory).order_by(SkillCategory.sort_order)
    if not include_inactive:
        q = q.where(SkillCategory.is_active.is_(True))
    result = await db.execute(q)
    cats = result.scalars().all()
    return SkillCategoriesResponse(
        categories=[
            SkillCategoryItem(
                id=str(c.id), code=c.code, label=c.label,
                sort_order=c.sort_order, is_active=c.is_active,
            )
            for c in cats
        ]
    )


@router.post("/categories")
async def create_category(
    body: SkillCategoryCreate,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> SkillCategoryItem:
    """创建技能分类（仅管理员）"""
    existing = await db.execute(
        select(SkillCategory).where(SkillCategory.code == body.code),
    )
    if existing.scalar_one_or_none():
        raise BusinessError(message=f"分类标识 '{body.code}' 已存在")
    cat = SkillCategory(code=body.code, label=body.label, sort_order=body.sort_order)
    db.add(cat)
    await db.flush()
    return SkillCategoryItem(
        id=str(cat.id), code=cat.code, label=cat.label,
        sort_order=cat.sort_order, is_active=cat.is_active,
    )


@router.patch("/categories/{category_id}")
async def update_category(
    category_id: UUID,
    body: SkillCategoryUpdate,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> SkillCategoryItem:
    """更新技能分类（仅管理员）"""
    result = await db.execute(
        select(SkillCategory).where(SkillCategory.id == category_id),
    )
    cat: SkillCategory | None = result.scalar_one_or_none()
    if not cat:
        raise NotFoundError("分类不存在")
    if body.code is not None:
        # 检查 code 唯一性
        dup = await db.execute(
            select(SkillCategory).where(
                SkillCategory.code == body.code,
                SkillCategory.id != category_id,
            ),
        )
        if dup.scalar_one_or_none():
            raise BusinessError(message=f"分类标识 '{body.code}' 已被占用")
        cat.code = body.code
    if body.label is not None:
        cat.label = body.label
    if body.sort_order is not None:
        cat.sort_order = body.sort_order
    if body.is_active is not None:
        cat.is_active = body.is_active
    await db.flush()
    return SkillCategoryItem(
        id=str(cat.id), code=cat.code, label=cat.label,
        sort_order=cat.sort_order, is_active=cat.is_active,
    )


@router.delete("/categories/{category_id}")
async def delete_category(
    category_id: UUID,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """删除技能分类（仅管理员）。已被技能引用的分类不会影响已有数据。"""
    result = await db.execute(
        select(SkillCategory).where(SkillCategory.id == category_id),
    )
    cat: SkillCategory | None = result.scalar_one_or_none()
    if not cat:
        raise NotFoundError("分类不存在")
    await db.delete(cat)
    await db.flush()
    return MessageResponse(detail="分类已删除")


@router.get("/pending-versions")
async def pending_version_skills(
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> PendingVersionSkillListResponse:
    """查询所有含待审核新版本的技能列表（仅管理员）"""
    rows: list[dict] = await SkillService.list_pending_version_skills(db)
    items = [
        PendingVersionSkillItem(
            id=str(r["id"]),
            name=r["name"],
            slug=r["slug"],
            version=r["version"],
            category=r["category"],
            author_id=str(r["author_id"]),
            pending_version_id=str(r["pending_version_id"]),
            pending_version=r["pending_version"],
            pending_created_at=r["pending_created_at"].isoformat() if r["pending_created_at"] else None,
        )
        for r in rows
    ]
    return PendingVersionSkillListResponse(items=items, total=len(items))


@router.get("/my")
async def my_skills(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillListResponse:
    """当前用户创建的技能列表"""
    items, total = await SkillService.list_skills(
        db,
        offset=offset,
        limit=limit,
        author_id=current_user.id,
    )
    return SkillListResponse(items=[_to_skill_response(s) for s in items], total=total)


# ── 压缩包导入 ────────────────────────────────────────────────


@router.post("/upload-archive")
async def upload_skill_archive(
    file: UploadFile = FastAPIFile(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillResponse:
    """上传标准格式压缩包（zip/rar）导入技能。

    压缩包需包含 SKILL.md（含 frontmatter）以及可选的 scripts/references/assets 目录。
    解析成功后创建草稿状态技能，压缩包不落盘。导入后后台自动生成时间线。
    """
    content_bytes: bytes = await file.read()
    filename: str = file.filename or "unknown.zip"
    s: Skill = await SkillService.import_from_archive(
        db,
        current_user.id,
        content_bytes,
        filename,
    )
    await _enqueue_timeline_if_needed(s, db)
    return _to_skill_response(s)


@router.post("/{skill_id}/versions/upload")
async def upload_new_version(
    skill_id: UUID,
    file: UploadFile = FastAPIFile(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillVersionDetailResponse:
    """上传压缩包提交新版本审核。

    解析 SKILL.md，校验 slug 一致和版本号递增，
    创建 PENDING 版本记录（不影响线上版本），等待管理员审核。
    """
    content_bytes: bytes = await file.read()
    filename: str = file.filename or "unknown.zip"
    sv: SkillVersion = await SkillService.upload_new_version(
        db, skill_id, current_user, content_bytes, filename,
    )
    return _to_version_detail(sv)


# ── 标准 CRUD ────────────────────────────────────────────────


@router.get("")
async def list_skills(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: SkillStatus | None = None,
    category: str | None = None,
    keyword: str | None = Query(None, description="按名称或标识模糊搜索"),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillListResponse:
    """技能列表（支持状态、分类、名称/标识关键字过滤）"""
    items, total = await SkillService.list_skills(
        db,
        offset=offset,
        limit=limit,
        status=status,
        category=category,
        keyword=keyword,
    )
    return SkillListResponse(items=[_to_skill_response(s) for s in items], total=total)


@router.post("")
async def create_skill(
    body: SkillCreate,
    current_user: User = Depends(
        require_role(UserRole.DEVELOPER, UserRole.ADMIN, UserRole.SUPER_ADMIN),
    ),
    db: AsyncSession = Depends(get_db),
) -> SkillResponse:
    """创建技能（草稿状态），需要 developer 及以上权限。content 非空时后台生成时间线。"""
    s: Skill = await SkillService.create_skill(
        db,
        author_id=current_user.id,
        name=body.name,
        slug=body.slug,
        description=body.description,
        content=body.content,
        category=body.category,
        tags=body.tags,
        version=body.version,
        license_=body.license,
        compatibility=body.compatibility,
        allowed_tools=body.allowed_tools,
        sort_order=body.sort_order,
    )
    await _enqueue_timeline_if_needed(s, db)
    return _to_skill_response(s)


@router.get("/{skill_id}")
async def get_skill(
    skill_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillDetailResponse:
    """技能详情（含完整 Markdown 内容、附件列表、审核历史）"""
    s: Skill = await SkillService.get_skill(db, skill_id)
    return _to_detail_response(s)


@router.patch("/{skill_id}")
async def update_skill(
    skill_id: UUID,
    body: SkillUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillResponse:
    """更新技能（仅作者或管理员可操作）。content 变更时后台重新生成时间线。"""
    s: Skill = await SkillService.update_skill(
        db,
        skill_id,
        current_user,
        name=body.name,
        description=body.description,
        content=body.content,
        category=body.category,
        tags=body.tags,
        version=body.version,
        license_=body.license,
        compatibility=body.compatibility,
        allowed_tools=body.allowed_tools,
        sort_order=body.sort_order,
        workflow_timeline=(
            [s.model_dump() for s in body.workflow_timeline]
            if body.workflow_timeline is not None
            else None
        ),
    )
    await _enqueue_timeline_if_needed(s, db)
    return _to_skill_response(s)


@router.delete("/{skill_id}")
async def delete_skill(
    skill_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """删除技能（仅 DRAFT/ARCHIVED 状态，作者或管理员可操作）"""
    await SkillService.delete_skill(db, skill_id, current_user)
    return MessageResponse(detail="技能已删除")


# ── 生命周期操作 ──────────────────────────────────────────────


@router.post("/{skill_id}/submit")
async def submit_skill(
    skill_id: UUID,
    current_user: User = Depends(
        get_current_user,
    ),
    db: AsyncSession = Depends(get_db),
) -> SkillResponse:
    """提交审核（校验 slug 格式 + description/content 非空）"""
    s: Skill = await SkillService.submit_for_review(db, skill_id, current_user)
    return _to_skill_response(s)


@router.post("/{skill_id}/review")
async def review_skill(
    skill_id: UUID,
    body: ReviewRequest,
    request: Request,
    reviewer: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> ReviewResponse:
    """审核技能（通过/拒绝 + 审核意见）"""
    review = await SkillService.review_skill(
        db,
        skill_id,
        reviewer.id,
        body.approved,
        body.comment,
    )
    add_audit_log(
        db, user_id=reviewer.id, action="SKILL_REVIEW",
        resource_type="skills", resource_id=str(skill_id),
        detail={"approved": body.approved, "comment": body.comment},
        request=request,
    )
    return ReviewResponse(review_id=str(review.id), status=review.status)


@router.post("/{skill_id}/publish")
async def publish_skill(
    skill_id: UUID,
    request: Request,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> SkillResponse:
    """发布/重新上架技能"""
    s: Skill = await SkillService.publish_skill(db, skill_id)
    add_audit_log(
        db, user_id=_user.id, action="SKILL_PUBLISH",
        resource_type="skills", resource_id=str(skill_id),
        detail={"name": s.name, "slug": s.slug},
        request=request,
    )
    return _to_skill_response(s)


@router.post("/{skill_id}/archive")
async def archive_skill(
    skill_id: UUID,
    request: Request,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> SkillResponse:
    """下架技能"""
    s: Skill = await SkillService.archive_skill(db, skill_id)
    add_audit_log(
        db, user_id=_user.id, action="SKILL_ARCHIVE",
        resource_type="skills", resource_id=str(skill_id),
        detail={"name": s.name, "slug": s.slug},
        request=request,
    )
    return _to_skill_response(s)


@router.post("/{skill_id}/install")
async def install_skill(
    skill_id: UUID,
    body: InstallRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> InstallResponse:
    """安装技能到项目（需为该项目所属工作空间的成员）。"""
    await check_project_access(db, UUID(body.project_id), current_user)
    inst = await SkillService.install_skill(db, skill_id, UUID(body.project_id))
    return InstallResponse(
        installation_id=str(inst.id),
        installed_version=inst.installed_version,
    )


# ── 时间线重新生成 ──────────────────────────────────────────


@router.post("/{skill_id}/regenerate-timeline")
async def regenerate_timeline(
    skill_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillDetailResponse:
    """从技能 content 重新生成工作流时间线（同步执行，覆盖现有）。仅作者或管理员可操作。"""
    s: Skill = await SkillService.get_skill(db, skill_id)
    _check_owner_or_admin(s, current_user)
    if not s.content or not s.content.strip():
        raise BusinessError(message="技能内容为空，无法生成时间线")
    timeline = await extract_timeline(db, s.content)
    s.workflow_timeline = timeline
    await db.flush()
    return _to_detail_response(s)


# ── 版本审核 ──────────────────────────────────────────────────


@router.post("/{skill_id}/versions/{version_id}/approve")
async def approve_version(
    skill_id: UUID,
    version_id: UUID,
    body: VersionReviewRequest,
    reviewer: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> SkillDetailResponse:
    """审核通过新版本 — 执行版本切换，后台重新生成时间线。仅管理员。"""
    s: Skill = await SkillService.approve_version(
        db, skill_id, version_id, reviewer.id, body.comment,
    )
    await _enqueue_timeline_if_needed(s, db)
    return _to_detail_response(s)


@router.post("/{skill_id}/versions/{version_id}/restore")
async def restore_version(
    skill_id: UUID,
    version_id: UUID,
    reviewer: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> SkillDetailResponse:
    """回退到历史版本 — 用目标 ARCHIVED 版本数据覆盖当前技能。仅管理员。

    回退后会自动将原当前版本保留在历史中（若尚未存在快照），后台重新生成时间线。
    """
    s: Skill = await SkillService.restore_version(
        db, skill_id, version_id, reviewer.id,
    )
    await _enqueue_timeline_if_needed(s, db)
    return _to_detail_response(s)


@router.post("/{skill_id}/versions/{version_id}/reject")
async def reject_version(
    skill_id: UUID,
    version_id: UUID,
    body: VersionReviewRequest,
    reviewer: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> SkillVersionDetailResponse:
    """驳回新版本 — 保留记录供作者查看驳回原因。仅管理员。"""
    sv: SkillVersion = await SkillService.reject_version(
        db, skill_id, version_id, reviewer.id, body.comment,
    )
    return _to_version_detail(sv)


@router.delete("/{skill_id}/versions/{version_id}")
async def withdraw_version(
    skill_id: UUID,
    version_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """撤回待审核版本（作者或管理员可操作）。"""
    await SkillService.withdraw_version(db, skill_id, version_id, current_user)
    return MessageResponse(detail="待审核版本已撤回")


# ── 版本历史 ──────────────────────────────────────────────────


@router.get("/{skill_id}/versions")
async def list_skill_versions(
    skill_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillVersionListResponse:
    """查询技能版本历史（含 PENDING / ARCHIVED / REJECTED）"""
    skill: Skill = await SkillService.get_skill(db, skill_id)
    versions: list[SkillVersion] = await SkillService.list_versions(db, skill_id)
    return SkillVersionListResponse(
        items=[_to_version_item(v, skill.version) for v in versions],
        current_version=skill.version,
    )


@router.get("/{skill_id}/versions/{version_id}")
async def get_skill_version(
    skill_id: UUID,
    version_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillVersionDetailResponse:
    """查看版本详情（含完整内容和附件列表）"""
    sv: SkillVersion = await SkillService.get_version(db, skill_id, version_id)
    return _to_version_detail(sv)


# ── 下载与预览 ───────────────────────────────────────────────


@router.get("/{skill_id}/download")
async def download_skill(
    skill_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """下载技能 zip 包（包含 SKILL.md + 附件目录结构）"""
    s: Skill = await SkillService.get_skill(db, skill_id)
    # 递增下载量
    s.downloads += 1
    await db.flush()
    zip_bytes: bytes = await SkillService.build_skill_zip(s)
    return Response(
        content=zip_bytes,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{s.slug}.zip"'},
    )


@router.get("/{skill_id}/preview")
async def preview_skill_md(
    skill_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillPreviewResponse:
    """预览生成的 SKILL.md 文件内容（含 frontmatter）"""
    s: Skill = await SkillService.get_skill(db, skill_id)
    markdown: str = SkillService.build_skill_md(s)
    return SkillPreviewResponse(markdown=markdown)


# ── 附件管理 ──────────────────────────────────────────────────


@router.post("/{skill_id}/files")
async def upload_skill_file(
    skill_id: UUID,
    file_type: str = Query(..., description="附件类型: script / reference / asset"),
    file_path: str = Query(..., description="相对路径，如 scripts/run.py"),
    file: UploadFile = FastAPIFile(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillFileResponse:
    """上传技能附件（scripts/references/assets）"""
    content_bytes: bytes = await file.read()
    file_name: str = file.filename or file_path.split("/")[-1]
    mime: str | None = file.content_type

    # 文本文件直接存内容，二进制文件暂不支持（后续可扩展 storage_key）
    text_content: str = content_bytes.decode("utf-8", errors="replace")

    sf: SkillFile = await SkillService.add_file(
        db,
        skill_id,
        current_user,
        file_type=file_type,
        file_path=file_path,
        file_name=file_name,
        content=text_content,
        mime_type=mime,
        size=len(content_bytes),
    )
    return SkillFileResponse(
        id=str(sf.id),
        file_type=sf.file_type,
        file_path=sf.file_path,
        file_name=sf.file_name,
        content=sf.content,
        mime_type=sf.mime_type,
        size=sf.size,
        created_at=sf.created_at.isoformat() if sf.created_at else None,
    )


@router.delete("/{skill_id}/files/{file_id}")
async def delete_skill_file(
    skill_id: UUID,
    file_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """删除技能附件"""
    await SkillService.delete_file(db, skill_id, file_id, current_user)
    return MessageResponse(detail="附件已删除")
