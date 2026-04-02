"""知识库服务 — 多模态索引 + 混合搜索（向量语义 + 全文检索 + RRF 融合）。"""

from __future__ import annotations

import asyncio
import json
import logging
from io import BytesIO
from typing import Any
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.config import settings
from apps.server.models.config import SystemConfig
from apps.server.models.enums import ContentType, IndexStatus, MemoryCategory
from apps.server.models.file import File
from apps.server.services.embedding_service import EmbeddingService
from apps.server.services.memory_service import MemoryService
from apps.server.services.processors import (
    ProcessedChunk,
    process_text_file, TEXT_MIMES,
    process_image_file, IMAGE_MIMES,
    process_video_file, VIDEO_MIMES,
)
from apps.server.storage.local import LocalFileStorage

logger = logging.getLogger(__name__)

_storage = LocalFileStorage(settings.file_storage_path)
_embedder = EmbeddingService()

# ── 配置加载（带缓存） ────────────────────────────────────────────

_index_config_cache: dict[str, Any] | None = None

_INDEX_CONFIG_DEFAULTS: dict[str, Any] = {
    "chunk_size": 512,
    "chunk_overlap": 64,
    "index_on_upload": True,
    "search_pool_multiplier": 5,
    "rrf_k": 60,
}


async def load_index_config(db: AsyncSession) -> dict[str, Any]:
    """从 system_config 加载 knowledge_index 参数，带内存缓存。"""
    global _index_config_cache
    if _index_config_cache is not None:
        return _index_config_cache
    result = await db.execute(
        select(SystemConfig).where(SystemConfig.key == "knowledge_index")
    )
    cfg = result.scalar_one_or_none()
    _index_config_cache = cfg.value if cfg and cfg.value else _INDEX_CONFIG_DEFAULTS
    return _index_config_cache


def invalidate_index_config_cache() -> None:
    global _index_config_cache
    _index_config_cache = None


def _to_pgvector(vec: list[float]) -> str:
    """将 float list 序列化为 pgvector 字面量。"""
    return json.dumps(vec)


def _dispatch_processor(
    content: bytes, mime_type: str, filename: str,
    chunk_size: int = 512, chunk_overlap: int = 64,
) -> list[ProcessedChunk]:
    if mime_type in IMAGE_MIMES:
        return process_image_file(content, mime_type, filename)
    if mime_type in VIDEO_MIMES:
        return process_video_file(content, mime_type, filename)
    return process_text_file(content, mime_type, chunk_size, chunk_overlap)


def _detect_content_type(mime_type: str) -> ContentType:
    if mime_type in IMAGE_MIMES:
        return ContentType.IMAGE
    if mime_type in VIDEO_MIMES:
        return ContentType.VIDEO
    return ContentType.TEXT


class KnowledgeService:

    @staticmethod
    async def index_file(
        db: AsyncSession,
        file_id: UUID,
        project_id: UUID,
        user_id: UUID,
    ) -> int:
        """索引单个文件到知识库。返回索引的 chunk 数量。"""
        idx_cfg = await load_index_config(db)

        file_record = (await db.execute(
            select(File).where(File.id == file_id)
        )).scalar_one_or_none()
        if not file_record:
            raise FileNotFoundError(f"文件不存在: {file_id}")

        content: bytes = await _storage.load(file_record.storage_key)
        mime: str = file_record.mime_type or "application/octet-stream"
        mime_content_type: ContentType = _detect_content_type(mime)

        await db.execute(text("""
            INSERT INTO file_index_status (file_id, project_id, status, content_type)
            VALUES (:fid, :pid, :status, :ctype)
            ON CONFLICT (file_id) DO UPDATE
                SET status = :status, content_type = :ctype,
                    error_message = NULL, updated_at = now()
        """), {
            "fid": str(file_id), "pid": str(project_id),
            "status": IndexStatus.PROCESSING, "ctype": mime_content_type,
        })
        await db.flush()

        try:
            chunks = await asyncio.to_thread(
                _dispatch_processor,
                content, mime, file_record.name,
                idx_cfg.get("chunk_size", 512),
                idx_cfg.get("chunk_overlap", 64),
            )
            if not chunks:
                await _update_index_status(db, file_id, IndexStatus.COMPLETED, 0)
                await db.commit()
                return 0

            await db.execute(
                text("DELETE FROM knowledge_embeddings WHERE file_id = :fid"),
                {"fid": str(file_id)},
            )

            memory = await MemoryService.push(
                db, project_id, user_id,
                key=f"file:{file_id}",
                content=file_record.name,
                category=MemoryCategory.KNOWLEDGE,
            )

            # 按 embedding 方式分组
            text_chunks: list[ProcessedChunk] = [c for c in chunks if c.needs_text_embedding]
            image_chunks: list[ProcessedChunk] = [c for c in chunks if not c.needs_text_embedding and c.image_data_uri]

            text_embeddings: list[list[float]] = (
                await _embedder.embed_texts(db, [c.chunk_text for c in text_chunks])
                if text_chunks else []
            )
            image_embeddings: list[list[float]] = (
                await _embedder.embed_images(db, [c.image_data_uri for c in image_chunks])
                if image_chunks else []
            )

            # 按原始顺序合并 chunk + embedding
            all_items: list[tuple[ProcessedChunk, list[float]]] = []
            ti: int = 0
            ii: int = 0
            for chunk in chunks:
                if chunk.needs_text_embedding:
                    all_items.append((chunk, text_embeddings[ti]))
                    ti += 1
                elif chunk.image_data_uri:
                    all_items.append((chunk, image_embeddings[ii]))
                    ii += 1

            for chunk, emb in all_items:
                thumb_key: str | None = None
                if chunk.thumbnail:
                    thumb_key = f"thumbnails/{file_id}/{chunk.chunk_index}.jpg"
                    await _storage.save(thumb_key, BytesIO(chunk.thumbnail))

                await db.execute(text("""
                    INSERT INTO knowledge_embeddings
                        (id, memory_id, file_id, chunk_index, chunk_text,
                         content_type, thumbnail_key, source_name,
                         embedding, metadata)
                    VALUES (
                        gen_random_uuid(), :mid, :fid, :ci, :ct,
                        :ctype, :tkey, :sname,
                        CAST(:emb AS vector), CAST(:meta AS jsonb)
                    )
                """), {
                    "mid": str(memory.id),
                    "fid": str(file_id),
                    "ci": chunk.chunk_index,
                    "ct": chunk.chunk_text,
                    "ctype": chunk.content_type,
                    "tkey": thumb_key,
                    "sname": file_record.name,
                    "emb": _to_pgvector(emb),
                    "meta": json.dumps(chunk.metadata, ensure_ascii=False) if chunk.metadata else None,
                })

            await _update_index_status(db, file_id, IndexStatus.COMPLETED, len(all_items))
            await db.commit()
            logger.info("文件索引完成 file_id=%s chunks=%d", file_id, len(all_items))
            return len(all_items)

        except Exception as exc:
            await _update_index_status(db, file_id, IndexStatus.FAILED, error=str(exc))
            await db.commit()
            logger.error("文件索引失败 file_id=%s: %s", file_id, exc)
            raise

    @staticmethod
    async def search(
        db: AsyncSession,
        query: str | None = None,
        image_url: str | None = None,
        query_embedding: list[float] | None = None,
        project_id: str | None = None,
        content_types: list[str] | None = None,
        top_k: int = 5,
    ) -> list[dict[str, Any]]:
        """多模态混合搜索：向量语义 + 全文检索 + RRF 融合排序。"""
        idx_cfg = await load_index_config(db)
        pool_size = top_k * idx_cfg.get("search_pool_multiplier", 5)
        rrf_k = idx_cfg.get("rrf_k", 60)

        if not query_embedding:
            if query and image_url:
                query_embedding = await _embedder.embed_fusion(db, text=query, image_url=image_url)
            elif image_url:
                query_embedding = await _embedder.embed_fusion(db, image_url=image_url)
            elif query:
                # 使用融合嵌入（enable_fusion=true），使文本查询向量同时兼容
                # 文本语义空间和视觉语义空间，支持跨模态搜索（如文本搜图片）
                query_embedding = await _embedder.embed_fusion(db, text=query)
            else:
                raise ValueError("query 和 image 至少需要提供一个")

        emb_str: str = _to_pgvector(query_embedding)

        filters: list[str] = []
        params: dict[str, Any] = {
            "embedding": emb_str,
            "query": query or "",
            "pool_size": pool_size,
            "top_k": top_k,
            "rrf_k": rrf_k,
        }

        if project_id:
            filters.append("AND m.project_id = :project_id")
            params["project_id"] = project_id
        if content_types:
            placeholders = ", ".join(f":ctype_{i}" for i in range(len(content_types)))
            filters.append(f"AND ke.content_type IN ({placeholders})")
            for i, ct in enumerate(content_types):
                params[f"ctype_{i}"] = ct

        filter_sql: str = " ".join(filters)
        has_text_query: bool = bool(query and query.strip())

        if has_text_query:
            sql = text(f"""
                WITH vector_search AS (
                    SELECT ke.id,
                           ROW_NUMBER() OVER (
                               ORDER BY ke.embedding <=> CAST(:embedding AS vector)
                           ) AS rank_v
                    FROM knowledge_embeddings ke
                    JOIN memories m ON m.id = ke.memory_id
                    WHERE ke.embedding IS NOT NULL {filter_sql}
                    ORDER BY ke.embedding <=> CAST(:embedding AS vector)
                    LIMIT :pool_size
                ),
                text_search AS (
                    SELECT ke.id,
                           ROW_NUMBER() OVER (
                               ORDER BY ts_rank(ke.tsv, plainto_tsquery('simple', :query)) DESC
                           ) AS rank_t
                    FROM knowledge_embeddings ke
                    JOIN memories m ON m.id = ke.memory_id
                    WHERE ke.tsv @@ plainto_tsquery('simple', :query) {filter_sql}
                    LIMIT :pool_size
                )
                SELECT
                    ke.id, ke.memory_id, ke.file_id, ke.chunk_index,
                    ke.chunk_text, ke.content_type, ke.thumbnail_key,
                    ke.source_name, ke.metadata,
                    m.project_id, m.key AS memory_key,
                    1 - (ke.embedding <=> CAST(:embedding AS vector)) AS similarity,
                    COALESCE(1.0 / (:rrf_k + v.rank_v), 0)
                        + COALESCE(1.0 / (:rrf_k + t.rank_t), 0) AS rrf_score
                FROM knowledge_embeddings ke
                JOIN memories m ON m.id = ke.memory_id
                LEFT JOIN vector_search v ON v.id = ke.id
                LEFT JOIN text_search t ON t.id = ke.id
                WHERE (v.id IS NOT NULL OR t.id IS NOT NULL)
                ORDER BY rrf_score DESC
                LIMIT :top_k
            """)
        else:
            sql = text(f"""
                SELECT
                    ke.id, ke.memory_id, ke.file_id, ke.chunk_index,
                    ke.chunk_text, ke.content_type, ke.thumbnail_key,
                    ke.source_name, ke.metadata,
                    m.project_id, m.key AS memory_key,
                    1 - (ke.embedding <=> CAST(:embedding AS vector)) AS similarity,
                    1 - (ke.embedding <=> CAST(:embedding AS vector)) AS rrf_score
                FROM knowledge_embeddings ke
                JOIN memories m ON m.id = ke.memory_id
                WHERE ke.embedding IS NOT NULL {filter_sql}
                ORDER BY ke.embedding <=> CAST(:embedding AS vector)
                LIMIT :top_k
            """)

        result = await db.execute(sql, params)
        return [
            {
                "id": str(row["id"]),
                "memory_id": str(row["memory_id"]),
                "file_id": str(row["file_id"]) if row["file_id"] else None,
                "chunk_index": row["chunk_index"],
                "chunk_text": row["chunk_text"],
                "content_type": row["content_type"],
                "thumbnail_key": row["thumbnail_key"],
                "source_name": row["source_name"],
                "metadata": row["metadata"],
                "project_id": str(row["project_id"]),
                "memory_key": row["memory_key"],
                "similarity": round(float(row["similarity"]), 4),
                "rrf_score": round(float(row["rrf_score"]), 6),
            }
            for row in result.mappings().all()
        ]

    @staticmethod
    async def delete_file_index(db: AsyncSession, file_id: UUID) -> None:
        await db.execute(
            text("DELETE FROM knowledge_embeddings WHERE file_id = :fid"),
            {"fid": str(file_id)},
        )
        await db.execute(
            text("DELETE FROM file_index_status WHERE file_id = :fid"),
            {"fid": str(file_id)},
        )
        await db.commit()

    @staticmethod
    async def get_index_status(db: AsyncSession, project_id: UUID) -> list[dict[str, Any]]:
        result = await db.execute(text("""
            SELECT
                fis.file_id, fis.status, fis.content_type,
                fis.chunk_count, fis.error_message,
                fis.created_at, fis.updated_at,
                f.name AS file_name, f.mime_type
            FROM file_index_status fis
            JOIN files f ON f.id = fis.file_id
            WHERE fis.project_id = :pid
            ORDER BY fis.updated_at DESC
        """), {"pid": str(project_id)})
        return [dict(r) for r in result.mappings().all()]


async def _update_index_status(
    db: AsyncSession,
    file_id: UUID,
    status: IndexStatus,
    chunk_count: int = 0,
    error: str | None = None,
) -> None:
    await db.execute(text("""
        UPDATE file_index_status
        SET status = :s, chunk_count = :c, error_message = :e, updated_at = now()
        WHERE file_id = :fid
    """), {"s": status, "c": chunk_count, "e": error, "fid": str(file_id)})
    await db.flush()
