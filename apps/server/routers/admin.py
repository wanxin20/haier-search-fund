"""Admin routes: dashboard, health, audit-logs, config, announcements, clients."""

from uuid import UUID

from pydantic import BaseModel
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.rbac import require_role
from apps.server.middleware.errors import NotFoundError
from apps.server.models.audit import Announcement, AuditLog
from apps.server.models.config import SystemConfig
from apps.server.models.user import User
from apps.server.models.enums import UserRole, AnnouncementCategory
from apps.server.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/api/admin", tags=["admin"])


# ── Health ────────────────────────────────────────────────────


@router.get("/health")
async def health():
    """Public health-check endpoint (no auth)."""
    return {"status": "ok"}


# ── Dashboard ─────────────────────────────────────────────────


@router.get("/dashboard")
async def dashboard(
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    return await AnalyticsService.dashboard(db)


# ── Audit Logs ────────────────────────────────────────────────


@router.get("/audit-logs")
async def audit_logs(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
    action: str | None = None,
    resource_type: str | None = None,
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    items, total = await AnalyticsService.audit_logs(
        db, offset, limit, action=action, resource_type=resource_type
    )
    return {
        "items": [
            {
                "id": str(a.id),
                "user_id": str(a.user_id) if a.user_id else None,
                "action": a.action,
                "resource_type": a.resource_type,
                "resource_id": a.resource_id,
                "detail": a.detail,
                "ip_address": a.ip_address,
                "created_at": a.created_at.isoformat() if a.created_at else None,
            }
            for a in items
        ],
        "total": total,
    }


# ── System Config ─────────────────────────────────────────────


class ConfigUpdate(BaseModel):
    value: dict | None = None
    description: str | None = None


@router.get("/config")
async def list_config(
    _admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(SystemConfig).order_by(SystemConfig.key))
    items = result.scalars().all()
    return [
        {
            "id": str(c.id),
            "key": c.key,
            "value": c.value,
            "description": c.description,
            "category": c.category,
        }
        for c in items
    ]


@router.put("/config/{config_id}")
async def update_config(
    config_id: UUID,
    body: ConfigUpdate,
    _admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(SystemConfig).where(SystemConfig.id == config_id))
    cfg = result.scalar_one_or_none()
    if not cfg:
        raise NotFoundError("配置项不存在")
    if body.value is not None:
        cfg.value = body.value
    if body.description is not None:
        cfg.description = body.description
    await db.flush()
    return {"id": str(cfg.id), "key": cfg.key, "detail": "Updated"}


# ── Announcements ─────────────────────────────────────────────


class AnnouncementCreate(BaseModel):
    title: str
    content: str
    category: AnnouncementCategory = AnnouncementCategory.INFO


class AnnouncementUpdate(BaseModel):
    title: str | None = None
    content: str | None = None
    category: AnnouncementCategory | None = None


def _ann_dict(a: Announcement) -> dict:
    return {
        "id": str(a.id),
        "title": a.title,
        "content": a.content,
        "category": a.category,
        "is_active": a.is_active,
        "author_id": str(a.author_id),
        "created_at": a.created_at.isoformat() if a.created_at else None,
        "updated_at": a.updated_at.isoformat() if a.updated_at else None,
    }


@router.get("/announcements")
async def list_announcements(
    active_only: bool = Query(True),
    db: AsyncSession = Depends(get_db),
):
    """公告列表（公开接口，客户端启动时拉取）"""
    q = select(Announcement).order_by(Announcement.created_at.desc())
    if active_only:
        q = q.where(Announcement.is_active == True)
    result = await db.execute(q)
    return [_ann_dict(a) for a in result.scalars().all()]


@router.post("/announcements")
async def create_announcement(
    body: AnnouncementCreate,
    admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    ann = Announcement(
        title=body.title,
        content=body.content,
        category=body.category,
        author_id=admin.id,
    )
    db.add(ann)
    await db.flush()
    return _ann_dict(ann)


@router.put("/announcements/{ann_id}")
async def update_announcement(
    ann_id: UUID,
    body: AnnouncementUpdate,
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Announcement).where(Announcement.id == ann_id))
    ann = result.scalar_one_or_none()
    if not ann:
        raise NotFoundError("公告不存在")
    if body.title is not None:
        ann.title = body.title
    if body.content is not None:
        ann.content = body.content
    if body.category is not None:
        ann.category = body.category
    await db.flush()
    return _ann_dict(ann)


@router.delete("/announcements/{ann_id}")
async def delete_announcement(
    ann_id: UUID,
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Announcement).where(Announcement.id == ann_id))
    ann = result.scalar_one_or_none()
    if not ann:
        raise NotFoundError("公告不存在")
    await db.delete(ann)
    await db.flush()
    return {"detail": "Deleted"}


@router.patch("/announcements/{ann_id}/toggle")
async def toggle_announcement(
    ann_id: UUID,
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Announcement).where(Announcement.id == ann_id))
    ann = result.scalar_one_or_none()
    if not ann:
        raise NotFoundError("公告不存在")
    ann.is_active = not ann.is_active
    await db.flush()
    return _ann_dict(ann)


# ── Connected Clients (placeholder) ──────────────────────────


@router.get("/clients")
async def list_clients(
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
):
    """Placeholder: returns connected client information (requires WebSocket tracking)."""
    return {"clients": [], "total": 0}
