"""技能商店路由 — Agent Skills 标准格式。

提供技能 CRUD、生命周期管理（提交/审核/发布/下架）、附件管理、安装、下载等接口。
技能内容为 Markdown 提示词模板（SKILL.md），遵循 https://agentskills.io 规范。
"""

from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, Query, UploadFile, File as FastAPIFile
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.middleware.rbac import require_role
from apps.server.models.enums import SkillStatus, UserRole
from apps.server.models.skill import Skill, SkillFile
from apps.server.models.user import User
from apps.server.schemas.common import MessageResponse
from apps.server.dependencies.project_access import check_project_access
from apps.server.schemas.skill import (
    InstallRequest,
    InstallResponse,
    ReviewRequest,
    ReviewResponse,
    SkillCategoriesResponse,
    SkillCategoryItem,
    SkillCreate,
    SkillDetailResponse,
    SkillFileResponse,
    SkillListResponse,
    SkillPreviewResponse,
    SkillResponse,
    SkillReviewItem,
    SkillUpdate,
)
from apps.server.services.skill_service import SkillService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/skills", tags=["skills"])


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
        created_at=s.created_at.isoformat() if s.created_at else None,
        content=s.content,
        license=s.license,
        compatibility=s.compatibility,
        allowed_tools=s.allowed_tools,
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


# ── 列表类接口（放在参数化路由之前，避免路由冲突） ──────────────


@router.get("/categories")
async def skill_categories(
    _user: User = Depends(get_current_user),
) -> SkillCategoriesResponse:
    """技能分类列表"""
    return SkillCategoriesResponse(
        categories=[
            SkillCategoryItem(code="analysis", label="数据分析"),
            SkillCategoryItem(code="research", label="行业研究"),
            SkillCategoryItem(code="document", label="文档处理"),
            SkillCategoryItem(code="visualization", label="可视化"),
            SkillCategoryItem(code="workflow", label="工作流"),
            SkillCategoryItem(code="coding", label="编程开发"),
            SkillCategoryItem(code="other", label="其他"),
        ]
    )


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
    current_user: User = Depends(
        require_role(UserRole.DEVELOPER, UserRole.ADMIN, UserRole.SUPER_ADMIN),
    ),
    db: AsyncSession = Depends(get_db),
) -> SkillResponse:
    """上传标准格式压缩包（zip/rar）导入技能。

    压缩包需包含 SKILL.md（含 frontmatter）以及可选的 scripts/references/assets 目录。
    解析成功后创建草稿状态技能，压缩包不落盘。
    """
    content_bytes: bytes = await file.read()
    filename: str = file.filename or "unknown.zip"
    s: Skill = await SkillService.import_from_archive(
        db,
        current_user.id,
        content_bytes,
        filename,
    )
    return _to_skill_response(s)


# ── 标准 CRUD ────────────────────────────────────────────────


@router.get("")
async def list_skills(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: SkillStatus | None = None,
    category: str | None = None,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillListResponse:
    """技能列表（支持状态和分类过滤）"""
    items, total = await SkillService.list_skills(
        db,
        offset=offset,
        limit=limit,
        status=status,
        category=category,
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
    """创建技能（草稿状态），需要 developer 及以上权限"""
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
    )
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
    """更新技能（仅作者或管理员可操作）"""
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
    )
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
        require_role(UserRole.DEVELOPER, UserRole.ADMIN, UserRole.SUPER_ADMIN),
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
    return ReviewResponse(review_id=str(review.id), status=review.status)


@router.post("/{skill_id}/publish")
async def publish_skill(
    skill_id: UUID,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> SkillResponse:
    """发布/重新上架技能"""
    s: Skill = await SkillService.publish_skill(db, skill_id)
    return _to_skill_response(s)


@router.post("/{skill_id}/archive")
async def archive_skill(
    skill_id: UUID,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> SkillResponse:
    """下架技能"""
    s: Skill = await SkillService.archive_skill(db, skill_id)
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
