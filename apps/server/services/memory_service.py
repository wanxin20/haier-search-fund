"""Memory and knowledge embedding management service."""

from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.errors import NotFoundError
from apps.server.models.memory import KnowledgeEmbedding, Memory
from apps.server.schemas.knowledge import EmbeddingMetadata
from apps.server.schemas.memory import MemoryMetadata


class MemoryService:
    @staticmethod
    async def list_memories(
        db: AsyncSession,
        project_id: UUID,
        user_id: UUID | None = None,
        category: str | None = None,
        offset: int = 0,
        limit: int = 100,
    ) -> tuple[list[Memory], int]:
        """列出项目记忆。user_id 为 None 时返回项目下所有用户的记忆（管理员场景）。"""
        q = select(Memory).where(Memory.project_id == project_id)
        count_q = (
            select(func.count())
            .select_from(Memory)
            .where(Memory.project_id == project_id)
        )
        if user_id is not None:
            q = q.where(Memory.user_id == user_id)
            count_q = count_q.where(Memory.user_id == user_id)
        if category:
            q = q.where(Memory.category == category)
            count_q = count_q.where(Memory.category == category)
        total = (await db.execute(count_q)).scalar() or 0
        result = await db.execute(q.offset(offset).limit(limit).order_by(Memory.updated_at.desc()))
        return list(result.scalars().all()), total

    @staticmethod
    async def push(
        db: AsyncSession,
        project_id: UUID,
        user_id: UUID,
        key: str,
        content: str,
        category: str = "general",
        metadata: MemoryMetadata | None = None,
    ) -> Memory:
        """Upsert a memory entry (insert or bump version)."""
        result = await db.execute(
            select(Memory).where(
                Memory.project_id == project_id,
                Memory.user_id == user_id,
                Memory.key == key,
            )
        )
        existing = result.scalar_one_or_none()
        if existing:
            existing.content = content
            existing.category = category
            existing.metadata_ = metadata.model_dump() if metadata else None
            existing.version += 1
            await db.flush()
            return existing

        mem = Memory(
            project_id=project_id,
            user_id=user_id,
            key=key,
            content=content,
            category=category,
            metadata_=metadata.model_dump() if metadata else None,
        )
        db.add(mem)
        await db.flush()
        return mem

    @staticmethod
    async def pull(
        db: AsyncSession, project_id: UUID, user_id: UUID, key: str
    ) -> Memory:
        result = await db.execute(
            select(Memory).where(
                Memory.project_id == project_id,
                Memory.user_id == user_id,
                Memory.key == key,
            )
        )
        mem = result.scalar_one_or_none()
        if not mem:
            raise NotFoundError(f"Memory key '{key}' not found")
        return mem

    @staticmethod
    async def get_by_id(db: AsyncSession, memory_id: UUID) -> Memory:
        result = await db.execute(select(Memory).where(Memory.id == memory_id))
        mem = result.scalar_one_or_none()
        if not mem:
            raise NotFoundError("记忆不存在")
        return mem

    @staticmethod
    async def delete(db: AsyncSession, memory_id: UUID) -> None:
        result = await db.execute(select(Memory).where(Memory.id == memory_id))
        mem = result.scalar_one_or_none()
        if not mem:
            raise NotFoundError("Memory not found")
        await db.delete(mem)
        await db.flush()

    @staticmethod
    async def add_embedding(
        db: AsyncSession,
        memory_id: UUID,
        chunk_index: int,
        chunk_text: str,
        metadata: EmbeddingMetadata | None = None,
    ) -> KnowledgeEmbedding:
        """Store a text chunk (embedding vector computed externally and inserted via raw SQL)."""
        emb = KnowledgeEmbedding(
            memory_id=memory_id,
            chunk_index=chunk_index,
            chunk_text=chunk_text,
            metadata_=metadata.model_dump() if metadata else None,
        )
        db.add(emb)
        await db.flush()
        return emb
