from __future__ import annotations

from pydantic import BaseModel


class SkillManifest(BaseModel):
    """Structured JSONB for skill.manifest"""
    category: str | None = None
    tags: list[str] | None = None
    min_version: str | None = None


class SkillResponse(BaseModel):
    id: str
    name: str
    slug: str
    description: str | None
    version: str
    author_id: str
    status: str
    downloads: int
    is_public: bool
    created_at: str | None


class SkillDetailResponse(SkillResponse):
    code: str
    manifest: SkillManifest | None


class SkillCreate(BaseModel):
    name: str
    slug: str
    code: str
    description: str | None = None
    manifest: SkillManifest | None = None


class SkillUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    code: str | None = None
    manifest: SkillManifest | None = None
    version: str | None = None


class ReviewRequest(BaseModel):
    approved: bool
    comment: str | None = None


class InstallRequest(BaseModel):
    project_id: str


class ReviewResponse(BaseModel):
    review_id: str
    status: str


class InstallResponse(BaseModel):
    installation_id: str
    installed_version: str


class SkillDownloadResponse(BaseModel):
    code: str
    manifest: SkillManifest | None


class SkillListResponse(BaseModel):
    items: list[SkillResponse]
    total: int


class ScanCodeRequest(BaseModel):
    code: str


class ScanResult(BaseModel):
    ok: bool
    risk_level: str
    issues: list[ScanIssueItem]


class ScanIssueItem(BaseModel):
    line: int
    col: int
    severity: str
    message: str


class SkillCategoryItem(BaseModel):
    code: str
    label: str


class SkillCategoriesResponse(BaseModel):
    categories: list[SkillCategoryItem]
