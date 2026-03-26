from __future__ import annotations

from pydantic import BaseModel

from apps.server.models.enums import ProjectStage


class ProjectResponse(BaseModel):
    id: str
    name: str
    description: str | None
    workspace_id: str
    owner_id: str | None
    stage: str
    priority: str
    created_at: str | None
    updated_at: str | None


class ProjectCreate(BaseModel):
    workspace_id: str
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
