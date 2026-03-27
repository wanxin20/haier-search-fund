"""User ORM model."""

from sqlalchemy import String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, UUIDMixin, TimestampMixin
from .enums import UserRole, UserStatus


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

    # Relationships
    workspaces = relationship("Workspace", back_populates="owner", lazy="selectin")
    projects = relationship("Project", back_populates="owner", lazy="selectin")
    # 作为成员参与的工作空间（通过 workspace_members 关联）
    workspace_memberships = relationship("WorkspaceMember", back_populates="user", lazy="selectin")

    def __repr__(self) -> str:
        return f"<User {self.username}>"
