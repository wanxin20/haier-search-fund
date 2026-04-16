"""技能 ORM 模型 — Agent Skills 标准格式。

每个技能对应一个标准目录结构（参考 https://agentskills.io/specification）：
  skill-name/
  ├── SKILL.md        → skills 表 (name/slug/description/content + frontmatter 字段)
  ├── scripts/        → skill_files 表 (file_type='script')
  ├── references/     → skill_files 表 (file_type='reference')
  └── assets/         → skill_files 表 (file_type='asset')

数据库中 slug 字段对应 SKILL.md frontmatter 的 name 字段（技能唯一标识，遵循规范命名规则）。
数据库中 name 字段为中文展示名，仅用于后台管理展示。
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
import uuid

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, Text, Boolean, func
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .base import Base, UUIDMixin, TimestampMixin
from .enums import SkillStatus, SkillVersionStatus, ReviewStatus


class SkillCategory(UUIDMixin, TimestampMixin, Base):
    """技能分类 — 动态管理，替代硬编码分类列表。"""
    __tablename__ = "skill_categories"

    code: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False,
    )  # 分类标识（英文），如 analysis
    label: Mapped[str] = mapped_column(
        String(128), nullable=False,
    )  # 分类显示名（中文），如 数据分析
    sort_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0,
    )  # 排序权重，越小越靠前
    is_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True,
    )  # 是否启用


class Skill(UUIDMixin, TimestampMixin, Base):
    """技能主表 — 对应 SKILL.md 的 frontmatter + body。"""
    __tablename__ = "skills"

    # ── 基本信息 ──
    name: Mapped[str] = mapped_column(
        String(128), nullable=False,
    )  # 展示名称（可中文），仅管理后台使用
    slug: Mapped[str] = mapped_column(
        String(64), unique=True, nullable=False,
    )  # 技能标识，对应 frontmatter.name 和目录名，格式: a-z0-9-
    description: Mapped[str] = mapped_column(
        Text, nullable=False, default="",
    )  # 对应 frontmatter.description，描述用途和触发条件

    # ── SKILL.md body（Markdown 提示词指令） ──
    content: Mapped[str] = mapped_column(
        Text, nullable=False, default="",
    )

    # ── frontmatter 可选字段 ──
    license: Mapped[str | None] = mapped_column(
        String(64), nullable=True,
    )  # 许可证，如 Apache-2.0
    compatibility: Mapped[str | None] = mapped_column(
        String(500), nullable=True,
    )  # 环境要求描述
    allowed_tools: Mapped[str | None] = mapped_column(
        Text, nullable=True,
    )  # 预授权工具列表（空格分隔），如 "Bash(git:*) Read Write"

    # ── metadata 扩展字段 ──
    category: Mapped[str | None] = mapped_column(
        String(64), nullable=True,
    )  # 分类标识
    tags: Mapped[list[str] | None] = mapped_column(
        JSONB, default=list,
    )  # 标签列表
    version: Mapped[str] = mapped_column(
        String(32), nullable=False, default="0.1.0",
    )  # 语义化版本号

    # ── 管理字段 ──
    author_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=SkillStatus.DRAFT,
    )
    downloads: Mapped[int] = mapped_column(Integer, default=0)
    is_public: Mapped[bool] = mapped_column(Boolean, default=False)
    sort_order: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0,
    )  # 排序权重（升序），默认 = 分类 sort_order*10000 + 分类内序号，后台可手动调整

    # ── 工作流时间线（AI 从 content 提取） ──
    workflow_timeline: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONB, default=list,
    )  # [{"step": 1, "title": "..."}, ...]

    # ── 旧字段（兼容，后续版本可删除） ──
    code: Mapped[str] = mapped_column(Text, nullable=False, default="")
    manifest: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    # ── 关联 ──
    files: Mapped[list["SkillFile"]] = relationship(
        "SkillFile", back_populates="skill",
        lazy="selectin", cascade="all, delete-orphan",
    )
    reviews: Mapped[list["SkillReview"]] = relationship(
        "SkillReview", back_populates="skill",
        lazy="selectin", cascade="all, delete-orphan",
    )
    installations: Mapped[list["SkillInstallation"]] = relationship(
        "SkillInstallation", back_populates="skill",
        lazy="selectin", cascade="all, delete-orphan",
    )
    versions: Mapped[list["SkillVersion"]] = relationship(
        "SkillVersion", back_populates="skill",
        lazy="noload", cascade="all, delete-orphan",
    )


class SkillFile(UUIDMixin, TimestampMixin, Base):
    """技能附件 — scripts/references/assets 目录下的文件。"""
    __tablename__ = "skill_files"

    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("skills.id", ondelete="CASCADE"),
        nullable=False,
    )
    file_type: Mapped[str] = mapped_column(
        String(16), nullable=False, default="reference",
    )  # script | reference | asset
    file_path: Mapped[str] = mapped_column(
        String(512), nullable=False,
    )  # 相对路径，如 "scripts/run.py"
    file_name: Mapped[str] = mapped_column(
        String(255), nullable=False,
    )
    content: Mapped[str | None] = mapped_column(
        Text, nullable=True,
    )  # 文本文件内容直接存储
    storage_key: Mapped[str | None] = mapped_column(
        Text, nullable=True,
    )  # 二进制文件存储路径
    mime_type: Mapped[str | None] = mapped_column(
        String(128), nullable=True,
    )
    size: Mapped[int] = mapped_column(BigInteger, default=0)

    skill: Mapped["Skill"] = relationship("Skill", back_populates="files")


class SkillReview(UUIDMixin, TimestampMixin, Base):
    """技能审核记录。"""
    __tablename__ = "skill_reviews"

    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("skills.id", ondelete="CASCADE"),
        nullable=False,
    )
    reviewer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=ReviewStatus.PENDING,
    )
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    # 保留旧字段兼容历史数据，新记录不再写入
    scan_result: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    skill: Mapped["Skill"] = relationship("Skill", back_populates="reviews")


class SkillInstallation(UUIDMixin, TimestampMixin, Base):
    """技能安装记录 — 记录哪个项目安装了哪个技能。"""
    __tablename__ = "skill_installations"

    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("skills.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    installed_version: Mapped[str] = mapped_column(
        String(32), nullable=False,
    )
    config: Mapped[dict[str, Any] | None] = mapped_column(
        JSONB, nullable=True,
    )

    skill: Mapped["Skill"] = relationship("Skill", back_populates="installations")


class SkillVersionFile(UUIDMixin, TimestampMixin, Base):
    """技能版本附件 — 存储 PENDING 版本的新附件和 ARCHIVED 版本的历史附件。"""
    __tablename__ = "skill_version_files"

    version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("skill_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    file_type: Mapped[str] = mapped_column(
        String(16), nullable=False, default="reference",
    )
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    storage_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    mime_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    size: Mapped[int] = mapped_column(BigInteger, default=0)

    version: Mapped["SkillVersion"] = relationship("SkillVersion", back_populates="files")


class SkillVersion(UUIDMixin, TimestampMixin, Base):
    """技能版本记录 — PENDING(待审核) / ARCHIVED(历史快照) / REJECTED(已驳回)。"""
    __tablename__ = "skill_versions"

    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("skills.id", ondelete="CASCADE"),
        nullable=False,
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    license: Mapped[str | None] = mapped_column(String(64), nullable=True)
    compatibility: Mapped[str | None] = mapped_column(String(500), nullable=True)
    allowed_tools: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tags: Mapped[list[str] | None] = mapped_column(JSONB, default=list)
    workflow_timeline: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONB, default=list,
    )

    # ── 审核字段 ──
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default=SkillVersionStatus.PENDING,
    )
    reviewer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    review_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )

    # ── 时间字段 ──
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )  # ARCHIVED: 该版本原始发布时间; PENDING: NULL

    # ── 关联 ──
    skill: Mapped["Skill"] = relationship("Skill", back_populates="versions")
    files: Mapped[list["SkillVersionFile"]] = relationship(
        "SkillVersionFile", back_populates="version",
        lazy="selectin", cascade="all, delete-orphan",
    )
