"""Project, ProjectMember and Conversation ORM models."""

from __future__ import annotations

from typing import Any
import uuid

from sqlalchemy import DateTime, ForeignKey, String, Text, Integer, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, UUIDMixin, TimestampMixin
from .enums import ProjectStage, ProjectMemberRole


class ProjectMember(Base):
    """项目成员关联表（多对多：project ↔ user）。

    role=owner 表示项目组长（创建者），role=member 表示被邀请的普通成员。
    每个 (project_id, user_id) 组合唯一，由数据库唯一约束保证。
    """
    __tablename__ = "project_members"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    # owner: 组长（创建者）；member: 普通成员
    role: Mapped[str] = mapped_column(
        String(16), nullable=False, default=ProjectMemberRole.MEMBER
    )

    created_at: Mapped[Any] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=True
    )

    project = relationship("Project", back_populates="members")
    user = relationship("User", back_populates="project_memberships", lazy="selectin")

    __table_args__ = (UniqueConstraint("project_id", "user_id"),)


class Project(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "projects"

    name: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    stage: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ProjectStage.PRE_INVESTMENT
    )
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    settings: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    owner = relationship("User", back_populates="projects")
    members = relationship(
        "ProjectMember", back_populates="project",
        cascade="all, delete-orphan", lazy="selectin",
    )
    conversations = relationship(
        "Conversation", back_populates="project", lazy="selectin"
    )


class Conversation(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "conversations"

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str | None] = mapped_column(String(256), nullable=True)
    messages: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    message_count: Mapped[int] = mapped_column(Integer, default=0)

    project = relationship("Project", back_populates="conversations")
