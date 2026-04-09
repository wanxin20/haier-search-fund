"""User ORM model."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import DateTime, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, UUIDMixin, TimestampMixin
from .enums import AuthSource, UserRole, UserStatus


class User(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "users"

    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    display_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    role: Mapped[str] = mapped_column(String(32), nullable=False, default=UserRole.USER)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=UserStatus.ACTIVE
    )

    # ── IAMA 统一身份认证 ─────────────────────────────────────
    iama_user_id: Mapped[str | None] = mapped_column(
        String(128), unique=True, nullable=True
    )
    iama_username: Mapped[str | None] = mapped_column(String(128), nullable=True)
    auth_source: Mapped[str] = mapped_column(
        String(32), nullable=False, default=AuthSource.LOCAL, server_default="local"
    )
    iama_access_token: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── 账户锁定 ─────────────────────────────────────────────
    failed_login_attempts: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    locked_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationships
    projects = relationship("Project", back_populates="owner", lazy="selectin", passive_deletes=True)
    # 作为成员参与的项目（通过 project_members 关联）
    project_memberships = relationship("ProjectMember", back_populates="user", lazy="selectin", cascade="all, delete-orphan", passive_deletes=True)

    def __repr__(self) -> str:
        return f"<User {self.username}>"
