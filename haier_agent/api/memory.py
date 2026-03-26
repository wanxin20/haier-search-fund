"""GET / PUT / DELETE /agent/memory — memory CRUD endpoints."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from . import OkResponse

from ..server.security import verify_local_token
from ..config import get_settings
from ..memory.manager import MemoryManager
from ..utils.logger import get_logger

logger = get_logger(__name__)


class MemoryItem(BaseModel):
    key: str
    value: str
    category: str = "general"


class MemoryPutRequest(BaseModel):
    key: str
    value: str
    category: str = "general"



def create_memory_router() -> APIRouter:
    router = APIRouter()

    def _mgr() -> MemoryManager:
        return MemoryManager(get_settings())

    @router.get("/memory", response_model=list[MemoryItem])
    async def list_memory(
        category: Optional[str] = Query(None),
        _=Depends(verify_local_token),
    ) -> list[MemoryItem]:
        mgr = _mgr()
        items = mgr.list_long_term(category=category)
        return [MemoryItem(key=k, value=v, category=c) for k, v, c in items]

    @router.put("/memory", response_model=OkResponse)
    async def upsert_memory(
        body: MemoryPutRequest,
        _=Depends(verify_local_token),
    ) -> OkResponse:
        mgr = _mgr()
        mgr.set_long_term(body.key, body.value, body.category)
        logger.info("memory_upsert", key=body.key)
        return OkResponse(ok=True)

    @router.delete("/memory", response_model=OkResponse)
    async def delete_memory(
        key: str = Query(...),
        _=Depends(verify_local_token),
    ) -> OkResponse:
        mgr = _mgr()
        deleted = mgr.delete_long_term(key)
        if not deleted:
            raise HTTPException(status_code=404, detail="记忆条目不存在")
        return OkResponse(ok=True)

    return router
