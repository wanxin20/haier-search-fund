"""Knowledge search routes: pgvector semantic search."""

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.models.user import User
from apps.server.schemas.knowledge import (
    KnowledgeSearchRequest,
    KnowledgeSearchItem,
    KnowledgeSearchResponse,
    EmbeddingMetadata,
)

router = APIRouter(prefix="/api/knowledge", tags=["knowledge"])


@router.post("/search")
async def search(
    body: KnowledgeSearchRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> KnowledgeSearchResponse:
    """全局语义搜索：基于 pgvector 余弦相似度检索知识库文档片段。

    客户端需先将查询文本转为 embedding 向量（1024 维），再调用此接口。
    """
    # 构建 pgvector 余弦距离查询
    embedding_str = "[" + ",".join(str(x) for x in body.query_embedding) + "]"

    # 基础查询：按余弦距离排序，返回 top_k 条
    sql = text(
        """
        SELECT
            ke.id,
            ke.memory_id,
            ke.chunk_index,
            ke.chunk_text,
            ke.metadata,
            m.project_id,
            m.key AS memory_key,
            1 - (ke.embedding <=> :embedding::vector) AS similarity
        FROM knowledge_embeddings ke
        JOIN memories m ON m.id = ke.memory_id
        WHERE ke.embedding IS NOT NULL
        {project_filter}
        ORDER BY ke.embedding <=> :embedding::vector
        LIMIT :top_k
    """.format(
            project_filter="AND m.project_id = :project_id" if body.project_id else ""
        )
    )

    params: dict[str, str | int] = {"embedding": embedding_str, "top_k": body.top_k}
    if body.project_id:
        params["project_id"] = body.project_id

    result = await db.execute(sql, params)
    rows = result.mappings().all()

    return KnowledgeSearchResponse(
        items=[
            KnowledgeSearchItem(
                id=str(row["id"]),
                memory_id=str(row["memory_id"]),
                chunk_index=row["chunk_index"],
                chunk_text=row["chunk_text"],
                metadata=row["metadata"],
                project_id=str(row["project_id"]),
                memory_key=row["memory_key"],
                similarity=round(float(row["similarity"]), 4),
            )
            for row in rows
        ],
    )
