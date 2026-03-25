"""Admin routes: dashboard, health, audit-logs, config, clients."""

from uuid import UUID

from pydantic import BaseModel
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.rbac import require_role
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
    _admin: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    return await AnalyticsService.dashboard(db)


# ── Audit Logs ────────────────────────────────────────────────

@router.get("/audit-logs")
async def audit_logs(
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=500),
    _admin: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    items, total = await AnalyticsService.audit_logs(db, offset, limit)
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
    _admin: User = Depends(require_role(UserRole.ADMIN)),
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
    _admin: User = Depends(require_role(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(SystemConfig).where(SystemConfig.id == config_id))
    cfg = result.scalar_one_or_none()
    if not cfg:
        from apps.server.middleware.errors import NotFoundError
        raise NotFoundError("Config not found")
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


@router.get("/announcements")
async def list_announcements(db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Announcement)
        .where(Announcement.is_active == True)
        .order_by(Announcement.created_at.desc())
    )
    return [
        {
            "id": str(a.id),
            "title": a.title,
            "content": a.content,
            "category": a.category,
            "created_at": a.created_at.isoformat() if a.created_at else None,
        }
        for a in result.scalars().all()
    ]


@router.post("/announcements")
async def create_announcement(
    body: AnnouncementCreate,
    admin: User = Depends(require_role(UserRole.ADMIN)),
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
    return {"id": str(ann.id), "title": ann.title}


# ── Connected Clients (placeholder) ──────────────────────────

@router.get("/clients")
async def list_clients(
    _admin: User = Depends(require_role(UserRole.ADMIN)),
):
    """Placeholder: returns connected client information (requires WebSocket tracking)."""
    return {"clients": [], "total": 0}
