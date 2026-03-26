"""Skill marketplace routes: CRUD + submit/review/publish/archive/install."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.middleware.rbac import require_role
from apps.server.models.user import User
from apps.server.models.skill import Skill
from apps.server.models.enums import UserRole, SkillStatus
from apps.server.services.skill_service import SkillService
from apps.server.services.skill_scanner import SkillScanner
from apps.server.schemas.skill import (
    SkillCreate, SkillUpdate, ReviewRequest, InstallRequest,
    SkillResponse, SkillDetailResponse, SkillListResponse,
    ReviewResponse, InstallResponse, SkillDownloadResponse,
    ScanCodeRequest, ScanResult,
    SkillCategoriesResponse, SkillCategoryItem,
)

router = APIRouter(prefix="/api/skills", tags=["skills"])


def _to_skill_response(s: Skill) -> SkillResponse:
    return SkillResponse(
        id=str(s.id), name=s.name, slug=s.slug, description=s.description,
        version=s.version, author_id=str(s.author_id), status=s.status,
        downloads=s.downloads, is_public=s.is_public,
        created_at=s.created_at.isoformat() if s.created_at else None,
    )


# ── 列表类接口（放在参数化路由之前，避免路由冲突） ──────────

@router.get("/categories")
async def skill_categories(
    _user: User = Depends(get_current_user),
) -> SkillCategoriesResponse:
    """技能分类列表（暂为硬编码，后续可改为数据库驱动）"""
    return SkillCategoriesResponse(categories=[
        SkillCategoryItem(code="analysis", label="数据分析"),
        SkillCategoryItem(code="research", label="行业研究"),
        SkillCategoryItem(code="document", label="文档处理"),
        SkillCategoryItem(code="visualization", label="可视化"),
        SkillCategoryItem(code="workflow", label="工作流"),
        SkillCategoryItem(code="other", label="其他"),
    ])


@router.get("/my")
async def my_skills(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillListResponse:
    """当前用户创建的技能列表"""
    items, total = await SkillService.list_skills(
        db, offset=offset, limit=limit, author_id=current_user.id
    )
    return SkillListResponse(items=[_to_skill_response(s) for s in items], total=total)


# ── 标准 CRUD ────────────────────────────────────────────────

@router.get("/")
async def list_skills(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    status: SkillStatus | None = None,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillListResponse:
    items, total = await SkillService.list_skills(db, offset=offset, limit=limit, status=status)
    return SkillListResponse(items=[_to_skill_response(s) for s in items], total=total)


@router.post("/")
async def create_skill(
    body: SkillCreate,
    current_user: User = Depends(require_role(UserRole.DEVELOPER, UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> SkillResponse:
    s = await SkillService.create_skill(
        db, current_user.id, body.name, body.slug, body.code, body.description, body.manifest
    )
    return _to_skill_response(s)


@router.get("/{skill_id}")
async def get_skill(
    skill_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillDetailResponse:
    s = await SkillService.get_skill(db, skill_id)
    return SkillDetailResponse(
        id=str(s.id), name=s.name, slug=s.slug, description=s.description,
        version=s.version, author_id=str(s.author_id), status=s.status,
        downloads=s.downloads, is_public=s.is_public,
        created_at=s.created_at.isoformat() if s.created_at else None,
        code=s.code, manifest=s.manifest,
    )


@router.patch("/{skill_id}")
async def update_skill(
    skill_id: UUID,
    body: SkillUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillResponse:
    s = await SkillService.update_skill(
        db, skill_id, current_user,
        name=body.name, description=body.description,
        code=body.code, manifest=body.manifest, version=body.version,
    )
    return _to_skill_response(s)


# ── 生命周期操作 ──────────────────────────────────────────────

@router.post("/{skill_id}/submit")
async def submit_skill(
    skill_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillResponse:
    s = await SkillService.submit_for_review(db, skill_id)
    return _to_skill_response(s)


@router.post("/{skill_id}/review")
async def review_skill(
    skill_id: UUID,
    body: ReviewRequest,
    reviewer: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> ReviewResponse:
    review = await SkillService.review_skill(
        db, skill_id, reviewer.id, body.approved, body.comment
    )
    return ReviewResponse(review_id=str(review.id), status=review.status)


@router.post("/{skill_id}/publish")
async def publish_skill(
    skill_id: UUID,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> SkillResponse:
    """发布/重新上架技能"""
    s = await SkillService.publish_skill(db, skill_id)
    return _to_skill_response(s)


@router.post("/{skill_id}/archive")
async def archive_skill(
    skill_id: UUID,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> SkillResponse:
    s = await SkillService.archive_skill(db, skill_id)
    return _to_skill_response(s)


@router.post("/{skill_id}/install")
async def install_skill(
    skill_id: UUID,
    body: InstallRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> InstallResponse:
    inst = await SkillService.install_skill(db, skill_id, UUID(body.project_id))
    return InstallResponse(installation_id=str(inst.id), installed_version=inst.installed_version)


@router.get("/{skill_id}/download")
async def download_skill_code(
    skill_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillDownloadResponse:
    s = await SkillService.get_skill(db, skill_id)
    return SkillDownloadResponse(code=s.code, manifest=s.manifest)


@router.post("/scan")
async def scan_code(body: ScanCodeRequest, _user: User = Depends(get_current_user)) -> ScanResult:
    """Scan arbitrary code without persisting."""
    return SkillScanner.scan(body.code)
