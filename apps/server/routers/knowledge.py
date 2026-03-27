"""Knowledge search routes: 多模态混合搜索 + 索引管理。"""

import asyncio
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.middleware.errors import AppError
from apps.server.models.user import User
from apps.server.schemas.common import MessageResponse
from apps.server.schemas.knowledge import (
    KnowledgeSearchRequest,
    KnowledgeSearchItem,
    KnowledgeSearchResponse,
    IndexFileRequest,
    IndexStatusItem,
)
from apps.server.services.knowledge_service import KnowledgeService

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])


# ── 搜索 ──────────────────────────────────────────────────────


@router.post("/search")
async def search(
    body: KnowledgeSearchRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KnowledgeSearchResponse:
    """多模态混合搜索：向量语义 + 全文检索 + RRF 融合排序。

    - 传 query(文本)：文本语义搜索 + 全文关键词搜索
    - 传 image(图片URL/Base64)：以图搜图、以图搜文
    - 同时传 query + image：图文融合搜索
    - 传 query_embedding：直接使用客户端预计算的向量
    - content_types 过滤返回类型：["text", "image", "video_frame"]
    """
    if not body.query and not body.image and not body.query_embedding:
        raise AppError(
            code="INVALID_SEARCH",
            message="query、image、query_embedding 至少需要提供一个",
            status_code=400,
        )

    results = await KnowledgeService.search(
        db,
        query=body.query,
        image_url=body.image,
        query_embedding=body.query_embedding,
        project_id=body.project_id,
        content_types=body.content_types,
        top_k=body.top_k,
    )

    items = [
        KnowledgeSearchItem(
            id=r["id"],
            memory_id=r["memory_id"],
            file_id=r["file_id"],
            chunk_index=r["chunk_index"],
            chunk_text=r["chunk_text"],
            content_type=r["content_type"] or "text",
            thumbnail_url=(
                f"/api/files/thumbnail/{r['thumbnail_key']}"
                if r.get("thumbnail_key") else None
            ),
            source_name=r["source_name"],
            metadata=r["metadata"],
            project_id=r["project_id"],
            memory_key=r["memory_key"],
            similarity=r["similarity"],
            rrf_score=r["rrf_score"],
        )
        for r in results
    ]

    return KnowledgeSearchResponse(items=items, total=len(items))


# ── 索引管理 ──────────────────────────────────────────────────


@router.post("/index/{file_id}")
async def index_file(
    file_id: UUID,
    project_id: UUID = Query(...),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """手动触发单个文件索引到知识库。"""
    count = await KnowledgeService.index_file(db, file_id, project_id, user.id)
    return MessageResponse(detail=f"已索引 {count} 个片段")


@router.post("/index/batch")
async def index_batch(
    body: IndexFileRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """批量索引文件到知识库。"""
    file_ids = body.file_ids or []
    pid = UUID(body.project_id)

    async def _index_one(fid: str) -> int:
        try:
            return await KnowledgeService.index_file(db, UUID(fid), pid, user.id)
        except Exception as exc:
            logger.error("批量索引单文件失败 file_id=%s: %s", fid, exc)
            return 0

    results = await asyncio.gather(*[_index_one(fid) for fid in file_ids])
    return MessageResponse(detail=f"已索引 {sum(results)} 个片段")


@router.delete("/index/{file_id}")
async def remove_index(
    file_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """删除文件的知识库索引。"""
    await KnowledgeService.delete_file_index(db, file_id)
    return MessageResponse(detail="索引已删除")


@router.get("/index/status/{project_id}")
async def index_status(
    project_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[IndexStatusItem]:
    """查看项目下所有文件的索引状态。"""
    rows = await KnowledgeService.get_index_status(db, project_id)
    return [
        IndexStatusItem(
            file_id=str(r["file_id"]),
            file_name=r["file_name"],
            mime_type=r.get("mime_type"),
            status=r["status"],
            content_type=r.get("content_type", "text"),
            chunk_count=r.get("chunk_count", 0),
            error_message=r.get("error_message"),
        )
        for r in rows
    ]
