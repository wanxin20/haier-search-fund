"""Admin routes: dashboard, health, audit-logs, config, announcements, clients."""

from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.errors import NotFoundError
from apps.server.middleware.rbac import require_role
from apps.server.utils.audit import add_audit_log
from apps.server.models.audit import Announcement, AuditLog
from apps.server.models.config import SystemConfig
from apps.server.models.user import User
from apps.server.models.enums import UserRole
from apps.server.services.analytics_service import AnalyticsService
from apps.server.schemas.admin import (
    HealthResponse, DashboardResponse,
    AuditLogItem, AuditLogListResponse,
    ConfigResponse, ConfigUpdateRequest,
    AnnouncementResponse, AnnouncementCreate, AnnouncementUpdate,
    ClientListResponse,
)
from apps.server.schemas.common import MessageResponse, IdResponse

router = APIRouter(prefix="/api/admin", tags=["admin"])


# ── Health ────────────────────────────────────────────────────


@router.get("/health")
async def health() -> HealthResponse:
    """Public health-check endpoint (no auth)."""
    return HealthResponse(status="ok")


# ── Dashboard ─────────────────────────────────────────────────


@router.get("/dashboard")
async def dashboard(
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> DashboardResponse:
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
) -> AuditLogListResponse:
    items, total = await AnalyticsService.audit_logs(
        db, offset, limit, action=action, resource_type=resource_type
    )
    return AuditLogListResponse(
        items=[
            AuditLogItem(
                id=str(a.id),
                user_id=str(a.user_id) if a.user_id else None,
                username=uname,
                action=a.action,
                resource_type=a.resource_type,
                resource_id=a.resource_id,
                detail=a.detail,
                ip_address=a.ip_address,
                created_at=a.created_at.isoformat() if a.created_at else None,
            )
            for a, uname in items
        ],
        total=total,
    )


# ── System Config ─────────────────────────────────────────────


@router.get("/config")
async def list_config(
    _admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> list[ConfigResponse]:
    result = await db.execute(select(SystemConfig).order_by(SystemConfig.key))
    items = result.scalars().all()
    return [
        ConfigResponse(
            id=str(c.id), key=c.key, value=c.value,
            description=c.description, category=c.category,
        )
        for c in items
    ]


@router.put("/config/{config_id}")
async def update_config(
    config_id: UUID,
    body: ConfigUpdateRequest,
    request: Request,
    _admin: User = Depends(require_role(UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> IdResponse:
    result = await db.execute(select(SystemConfig).where(SystemConfig.id == config_id))
    cfg = result.scalar_one_or_none()
    if not cfg:
        raise NotFoundError("配置项不存在")
    old_value = cfg.value
    if body.value is not None:
        cfg.value = body.value if isinstance(body.value, dict) else {"_value": body.value}
    if body.description is not None:
        cfg.description = body.description
    await db.flush()

    add_audit_log(
        db, user_id=_admin.id, action="CONFIG_UPDATE",
        resource_type="config", resource_id=cfg.key,
        detail={"old_value": old_value, "new_value": cfg.value},
        request=request,
    )

    # 配置变更后清除对应的服务层缓存，使其热更新
    if cfg.key == "embedding_model":
        from apps.server.services.embedding_service import invalidate_embedding_config_cache
        invalidate_embedding_config_cache()
    elif cfg.key == "knowledge_index":
        from apps.server.services.knowledge_service import invalidate_index_config_cache
        invalidate_index_config_cache()
    elif cfg.key == "timeline_llm":
        from apps.server.services.timeline_service import invalidate_timeline_llm_cache
        invalidate_timeline_llm_cache()

    return IdResponse(id=str(cfg.id), detail="Updated")


# ── Announcements ─────────────────────────────────────────────


def _to_announcement_response(a: Announcement) -> AnnouncementResponse:
    return AnnouncementResponse(
        id=str(a.id), title=a.title, content=a.content,
        category=a.category, is_active=a.is_active,
        author_id=str(a.author_id),
        created_at=a.created_at.isoformat() if a.created_at else None,
        updated_at=a.updated_at.isoformat() if a.updated_at else None,
    )


@router.get("/announcements")
async def list_announcements(
    active_only: bool = Query(True),
    db: AsyncSession = Depends(get_db),
) -> list[AnnouncementResponse]:
    """公告列表（公开接口，客户端启动时拉取）"""
    q = select(Announcement).order_by(Announcement.created_at.desc())
    if active_only:
        q = q.where(Announcement.is_active == True)
    result = await db.execute(q)
    return [_to_announcement_response(a) for a in result.scalars().all()]


@router.post("/announcements")
async def create_announcement(
    body: AnnouncementCreate,
    admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> AnnouncementResponse:
    ann = Announcement(
        title=body.title,
        content=body.content,
        category=body.category,
        author_id=admin.id,
    )
    db.add(ann)
    await db.flush()
    return _to_announcement_response(ann)


@router.put("/announcements/{ann_id}")
async def update_announcement(
    ann_id: UUID,
    body: AnnouncementUpdate,
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> AnnouncementResponse:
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
    return _to_announcement_response(ann)


@router.delete("/announcements/{ann_id}")
async def delete_announcement(
    ann_id: UUID,
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    result = await db.execute(select(Announcement).where(Announcement.id == ann_id))
    ann = result.scalar_one_or_none()
    if not ann:
        raise NotFoundError("公告不存在")
    await db.delete(ann)
    await db.flush()
    return MessageResponse(detail="Deleted")


@router.patch("/announcements/{ann_id}/toggle")
async def toggle_announcement(
    ann_id: UUID,
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> AnnouncementResponse:
    result = await db.execute(select(Announcement).where(Announcement.id == ann_id))
    ann = result.scalar_one_or_none()
    if not ann:
        raise NotFoundError("公告不存在")
    ann.is_active = not ann.is_active
    await db.flush()
    return _to_announcement_response(ann)


# ── Connected Clients (placeholder) ──────────────────────────


@router.get("/clients")
async def list_clients(
    _admin: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
) -> ClientListResponse:
    """Placeholder: returns connected client information (requires WebSocket tracking)."""
    return ClientListResponse(clients=[], total=0)
