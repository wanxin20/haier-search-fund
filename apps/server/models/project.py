"""Workspace, Project and Conversation ORM models."""

from __future__ import annotations

from typing import Any
import uuid

from sqlalchemy import DateTime, ForeignKey, String, Text, Integer, func
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, UUIDMixin, TimestampMixin
from .enums import ProjectStage, WorkspaceMemberRole


class WorkspaceMember(Base):
    """工作空间成员关联表（多对多：workspace ↔ user）。

    role=owner 表示工作空间创建者（组长），role=member 表示被邀请的普通成员。
    每个 (workspace_id, user_id) 组合唯一，由数据库唯一约束保证。
    """
    __tablename__ = "workspace_members"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    # owner: 创建者；member: 普通成员
    role: Mapped[str] = mapped_column(
        String(16), nullable=False, default=WorkspaceMemberRole.MEMBER
    )

    created_at: Mapped[Any] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=True
    )

    workspace = relationship("Workspace", back_populates="members")
    user = relationship("User", back_populates="workspace_memberships", lazy="selectin")


class Workspace(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "workspaces"

    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    settings: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    owner = relationship("User", back_populates="workspaces")
    projects = relationship("Project", back_populates="workspace", lazy="selectin")
    members = relationship("WorkspaceMember", back_populates="workspace", cascade="all, delete-orphan", lazy="selectin")


class Project(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "projects"

    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    workspace_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
    )
    owner_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    stage: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ProjectStage.RESEARCH
    )
    priority: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    settings: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    workspace = relationship("Workspace", back_populates="projects")
    owner = relationship("User", back_populates="projects")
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
