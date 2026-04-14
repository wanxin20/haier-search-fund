"""Workflow ORM model."""

from typing import Any
import uuid

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from .base import Base, UUIDMixin, TimestampMixin
from .enums import TriggerType, WorkflowStatus


class Workflow(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "workflows"

    # 工作流创建者；用户删除后置 NULL，由 admin 接管编辑权限
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    trigger_type: Mapped[str] = mapped_column(
        String(32), nullable=False, default=TriggerType.MANUAL
    )
    trigger_config: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    steps: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    # 变量元信息：list[{key, question, default, hint}]，运行前用户填表依据此
    variables: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=WorkflowStatus.DRAFT
    )
    last_run_at: Mapped[str | None] = mapped_column(String(64), nullable=True)
    run_count: Mapped[int] = mapped_column(default=0)
    # 来源追踪：工作流从哪次会话提炼 / 哪个项目来
    source_session_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    source_project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="SET NULL"),
        nullable=True,
    )
