"""Memory and KnowledgeEmbedding ORM models."""

from typing import Any
import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, UUIDMixin, TimestampMixin
from .enums import MemoryCategory


class Memory(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "memories"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    category: Mapped[str] = mapped_column(
        String(64), nullable=False, default=MemoryCategory.GENERAL
    )
    key: Mapped[str] = mapped_column(String(256), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_: Mapped[dict[str, Any] | None] = mapped_column(
        "metadata", JSONB, nullable=True
    )
    version: Mapped[int] = mapped_column(default=1)


class KnowledgeEmbedding(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "knowledge_embeddings"

    memory_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("memories.id", ondelete="CASCADE"),
        nullable=False,
    )
    chunk_index: Mapped[int] = mapped_column(default=0)
    chunk_text: Mapped[str] = mapped_column(Text, nullable=False)
    # pgvector column is defined via raw SQL in migration; SQLAlchemy sees it as a generic column
    # embedding: vector(1024) - handled at migration level
    # tsv: tsvector - handled at migration level (trigger auto-maintained)

    # ── 多模态扩展字段（003 迁移添加）──
    content_type: Mapped[str | None] = mapped_column(
        String(16), default="text", server_default="text"
    )
    thumbnail_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("files.id", ondelete="CASCADE"),
        nullable=True,
    )
    source_name: Mapped[str | None] = mapped_column(String(255), nullable=True)

    metadata_: Mapped[dict[str, Any] | None] = mapped_column(
        "metadata", JSONB, nullable=True
    )
