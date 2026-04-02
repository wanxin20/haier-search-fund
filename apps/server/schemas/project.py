from __future__ import annotations

from pydantic import BaseModel

from apps.server.models.enums import ProjectStage


class ProjectResponse(BaseModel):
    id: str
    name: str
    description: str | None
    owner_id: str | None
    stage: str
    priority: str
    member_count: int | None = None
    created_at: str | None
    updated_at: str | None


class ProjectCreate(BaseModel):
    name: str
    description: str | None = None


class ProjectUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    settings: ProjectSettings | None = None
    priority: str | None = None


class ProjectSettings(BaseModel):
    """Structured JSONB for project.settings"""
    pass  # Extend as fields are defined


class StageUpdate(BaseModel):
    stage: ProjectStage
    comment: str | None = None


class ProjectListResponse(BaseModel):
    items: list[ProjectResponse]
    total: int


class TimelineEvent(BaseModel):
    action: str
    detail: TimelineEventDetail | None
    created_at: str | None
    user_id: str | None


class TimelineEventDetail(BaseModel):
    current: str | None = None
    target: str | None = None
    allowed: list[str] | None = None


class TimelineResponse(BaseModel):
    project_id: str
    events: list[TimelineEvent]


# ── 项目成员 ──────────────────────────────────────────────────

class ProjectMemberResponse(BaseModel):
    user_id: str
    username: str
    display_name: str | None
    role: str
    joined_at: str | None


class ProjectMemberListResponse(BaseModel):
    items: list[ProjectMemberResponse]
    total: int


class AddProjectMemberRequest(BaseModel):
    user_id: str
