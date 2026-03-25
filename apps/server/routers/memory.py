"""Memory sync routes: push, pull, list, update, delete."""

from uuid import UUID

from pydantic import BaseModel
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.models.user import User
from apps.server.models.enums import MemoryCategory
from apps.server.services.memory_service import MemoryService

router = APIRouter(prefix="/api/memory", tags=["memory"])


class MemoryPush(BaseModel):
    project_id: UUID
    key: str
    content: str
    category: MemoryCategory = MemoryCategory.GENERAL
    metadata: dict | None = None


class MemoryPull(BaseModel):
    project_id: UUID
    key: str


def _mem_dict(m) -> dict:
    return {
        "id": str(m.id),
        "project_id": str(m.project_id),
        "user_id": str(m.user_id),
        "category": m.category,
        "key": m.key,
        "content": m.content,
        "version": m.version,
        "updated_at": m.updated_at.isoformat() if m.updated_at else None,
    }


@router.get("/")
async def list_memories(
    project_id: UUID = Query(...),
    category: str | None = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    items, total = await MemoryService.list_memories(
        db, project_id, current_user.id, category, offset, limit
    )
    return {"items": [_mem_dict(m) for m in items], "total": total}


@router.post("/push")
async def push(
    body: MemoryPush,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    m = await MemoryService.push(
        db, body.project_id, current_user.id, body.key, body.content, body.category, body.metadata
    )
    return _mem_dict(m)


@router.post("/pull")
async def pull(
    body: MemoryPull,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    m = await MemoryService.pull(db, body.project_id, current_user.id, body.key)
    return _mem_dict(m)


@router.put("/{memory_id}")
async def update_memory(
    memory_id: UUID,
    body: MemoryPush,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    m = await MemoryService.push(
        db, body.project_id, current_user.id, body.key, body.content, body.category, body.metadata
    )
    return _mem_dict(m)


@router.delete("/{memory_id}")
async def delete_memory(
    memory_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await MemoryService.delete(db, memory_id)
    return {"detail": "Deleted"}
