from __future__ import annotations

from pydantic import BaseModel

from apps.server.models.enums import AnnouncementCategory


class HealthResponse(BaseModel):
    status: str


class RecentAudit(BaseModel):
    id: str
    action: str
    resource_type: str
    resource_id: str | None
    created_at: str | None


class DashboardResponse(BaseModel):
    users: int
    projects: int
    projects_by_stage: dict[str, int]  # OK: simple str->int mapping
    files: int
    skills: int
    skills_by_status: dict[str, int]  # OK: simple str->int mapping
    memories: int
    workflows: int
    recent_audits: list[RecentAudit]


class AuditLogItem(BaseModel):
    id: str
    user_id: str | None
    username: str | None = None
    action: str
    resource_type: str
    resource_id: str | None
    detail: AuditDetail | None
    ip_address: str | None
    created_at: str | None


class AuditDetail(BaseModel):
    """Structured JSONB for audit_log.detail — pass-through for now"""
    class Config:
        extra = "allow"


class AuditLogListResponse(BaseModel):
    items: list[AuditLogItem]
    total: int


class ConfigResponse(BaseModel):
    id: str
    key: str
    value: ConfigValue | None
    description: str | None
    category: str


class ConfigValue(BaseModel):
    """Structured JSONB for system_config.value — pass-through for now"""
    class Config:
        extra = "allow"


class ConfigUpdateRequest(BaseModel):
    value: ConfigValue | None = None
    description: str | None = None


class AnnouncementResponse(BaseModel):
    id: str
    title: str
    content: str
    category: str
    is_active: bool
    author_id: str
    created_at: str | None
    updated_at: str | None


class AnnouncementCreate(BaseModel):
    title: str
    content: str
    category: AnnouncementCategory = AnnouncementCategory.INFO


class AnnouncementUpdate(BaseModel):
    title: str | None = None
    content: str | None = None
    category: AnnouncementCategory | None = None


class ClientListResponse(BaseModel):
    clients: list[str]
    total: int
