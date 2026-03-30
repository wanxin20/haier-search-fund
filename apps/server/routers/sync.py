"""Sync routes: push/pull/resolve/status for client-server state synchronisation."""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.middleware.errors import NotFoundError
from apps.server.models.memory import Memory
from apps.server.models.user import User
from apps.server.dependencies.project_access import check_project_access
from apps.server.schemas.sync import (
    SyncPushRequest, SyncPullRequest, SyncResolveRequest,
    SyncResultItem, SyncPushResponse,
    SyncPullItem, SyncPullResponse,
    SyncResolveResponse,
    SyncStatusItem, SyncStatusResponse,
)

router = APIRouter(prefix="/api/sync", tags=["sync"])


@router.post("/push")
async def sync_push(
    body: SyncPushRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SyncPushResponse:
    """Push a batch of memory items from the client to the server."""
    await check_project_access(db, UUID(body.project_id), current_user)
    results: list[SyncResultItem] = []
    for item in body.items:
        result = await db.execute(
            select(Memory).where(
                Memory.project_id == UUID(body.project_id),
                Memory.user_id == current_user.id,
                Memory.key == item.key,
            )
        )
        existing = result.scalar_one_or_none()

        if existing:
            if item.version <= existing.version:
                results.append(SyncResultItem(key=item.key, status="conflict", server_version=existing.version))
                continue
            existing.content = item.content
            existing.category = item.category
            existing.version = item.version
        else:
            mem = Memory(
                project_id=UUID(body.project_id),
                user_id=current_user.id,
                key=item.key,
                content=item.content,
                category=item.category,
                version=item.version,
            )
            db.add(mem)

        results.append(SyncResultItem(key=item.key, status="ok", version=item.version))

    await db.flush()
    return SyncPushResponse(results=results)


@router.post("/pull")
async def sync_pull(
    body: SyncPullRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SyncPullResponse:
    """Pull memory items from the server to the client."""
    await check_project_access(db, UUID(body.project_id), current_user)
    q = select(Memory).where(
        Memory.project_id == UUID(body.project_id),
        Memory.user_id == current_user.id,
    )
    if body.keys:
        q = q.where(Memory.key.in_(body.keys))

    result = await db.execute(q)
    items = result.scalars().all()
    return SyncPullResponse(
        items=[
            SyncPullItem(
                key=m.key, content=m.content, category=m.category,
                version=m.version,
                updated_at=m.updated_at.isoformat() if m.updated_at else None,
            )
            for m in items
        ]
    )


@router.post("/resolve")
async def sync_resolve(
    body: SyncResolveRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SyncResolveResponse:
    """Force-resolve a conflict by overwriting the server-side version."""
    await check_project_access(db, UUID(body.project_id), current_user)
    result = await db.execute(
        select(Memory).where(
            Memory.project_id == UUID(body.project_id),
            Memory.user_id == current_user.id,
            Memory.key == body.key,
        )
    )
    existing = result.scalar_one_or_none()
    if not existing:
        raise NotFoundError("Memory key not found on server")

    existing.content = body.content
    existing.version = body.version
    await db.flush()
    return SyncResolveResponse(key=existing.key, version=existing.version, status="resolved")


@router.get("/status")
async def sync_status(
    project_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SyncStatusResponse:
    """Return summary of all memory keys and their versions for delta sync."""
    await check_project_access(db, project_id, current_user)
    result = await db.execute(
        select(Memory.key, Memory.version, Memory.updated_at).where(
            Memory.project_id == project_id,
            Memory.user_id == current_user.id,
        )
    )
    return SyncStatusResponse(
        items=[
            SyncStatusItem(
                key=row[0], version=row[1],
                updated_at=row[2].isoformat() if row[2] else None,
            )
            for row in result.all()
        ]
    )
