"""Skill, SkillReview and SkillInstallation ORM models."""

from typing import Any
import uuid

from sqlalchemy import ForeignKey, Integer, String, Text, Boolean
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, UUIDMixin, TimestampMixin
from .enums import SkillStatus, ReviewStatus


class Skill(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "skills"

    name: Mapped[str] = mapped_column(String(128), nullable=False)
    slug: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False, default="0.1.0")
    author_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=SkillStatus.DRAFT
    )
    code: Mapped[str] = mapped_column(Text, nullable=False, default="")
    manifest: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    downloads: Mapped[int] = mapped_column(Integer, default=0)
    is_public: Mapped[bool] = mapped_column(Boolean, default=False)

    reviews = relationship("SkillReview", back_populates="skill", lazy="selectin")
    installations = relationship(
        "SkillInstallation", back_populates="skill", lazy="selectin"
    )


class SkillReview(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "skill_reviews"

    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skills.id", ondelete="CASCADE"), nullable=False
    )
    reviewer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ReviewStatus.PENDING
    )
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    scan_result: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    skill = relationship("Skill", back_populates="reviews")


class SkillInstallation(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "skill_installations"

    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("skills.id", ondelete="CASCADE"), nullable=False
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    installed_version: Mapped[str] = mapped_column(String(32), nullable=False)
    config: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    skill = relationship("Skill", back_populates="installations")
