"""技能 Schema — Agent Skills 标准格式（Markdown 提示词模板）。

规范参考: https://agentskills.io/specification
数据库 slug 字段对应 SKILL.md frontmatter 的 name（技能标识，a-z0-9-）。
数据库 name 字段为中文展示名，仅管理后台使用。
"""

from __future__ import annotations

from pydantic import BaseModel, Field


# ── 工作流时间线步骤 ─────────────────────────────────────────

class WorkflowTimelineStep(BaseModel):
    """工作流时间线单步骤"""
    step: int = Field(..., ge=1, description="步骤序号")
    title: str = Field(..., max_length=30, description="步骤标题")


# ── 请求 ──────────────────────────────────────────────────────

class SkillCreate(BaseModel):
    """创建技能请求"""
    name: str                              # 展示名称（可中文）
    slug: str                              # 技能标识（a-z0-9-，对应 frontmatter.name 和目录名）
    description: str = ""                  # 技能描述（对应 frontmatter.description）
    content: str = ""                      # SKILL.md body（Markdown 提示词指令）
    category: str | None = None            # 分类
    tags: list[str] | None = None          # 标签
    version: str = "0.1.0"                 # 版本号
    license: str | None = None             # 许可证
    compatibility: str | None = None       # 环境要求
    allowed_tools: str | None = None       # 预授权工具列表
    sort_order: int | None = None          # 排序权重（留空则按分类规则自动计算）


class SkillUpdate(BaseModel):
    """更新技能请求（所有字段可选）"""
    name: str | None = None
    description: str | None = None
    content: str | None = None
    category: str | None = None
    tags: list[str] | None = None
    version: str | None = None
    license: str | None = None
    compatibility: str | None = None
    allowed_tools: str | None = None
    sort_order: int | None = None          # 手动调整排序
    workflow_timeline: list[WorkflowTimelineStep] | None = None  # 手动编辑时间线


class ReviewRequest(BaseModel):
    """审核请求"""
    approved: bool
    comment: str | None = None


class InstallRequest(BaseModel):
    """安装请求"""
    project_id: str


# ── 响应 ──────────────────────────────────────────────────────

class SkillResponse(BaseModel):
    """技能列表项"""
    id: str
    name: str
    slug: str
    description: str | None = None
    version: str
    author_id: str
    status: str
    category: str | None = None
    tags: list[str] | None = None
    downloads: int
    is_public: bool
    sort_order: int
    created_at: str | None = None


class SkillDetailResponse(SkillResponse):
    """技能详情（含完整 Markdown 内容、附件列表、审核历史、工作流时间线）"""
    content: str
    license: str | None = None
    compatibility: str | None = None
    allowed_tools: str | None = None
    workflow_timeline: list[WorkflowTimelineStep] = []
    files: list[SkillFileResponse] = []
    reviews: list[SkillReviewItem] = []


class SkillFileResponse(BaseModel):
    """技能附件（含文本内容）"""
    id: str
    file_type: str
    file_path: str
    file_name: str
    content: str | None = None
    mime_type: str | None = None
    size: int = 0
    created_at: str | None = None


class SkillReviewItem(BaseModel):
    """审核记录"""
    id: str
    reviewer_id: str
    status: str
    comment: str | None = None
    created_at: str | None = None


class ReviewResponse(BaseModel):
    """审核操作响应"""
    review_id: str
    status: str


class InstallResponse(BaseModel):
    """安装操作响应"""
    installation_id: str
    installed_version: str


class SkillDownloadResponse(BaseModel):
    """下载技能 — 返回完整的 SKILL.md 文件内容或 zip 信息"""
    filename: str              # "{slug}.md" 或 "{slug}.zip"
    markdown: str              # 组装的完整 frontmatter + content


class SkillListResponse(BaseModel):
    """技能列表响应"""
    items: list[SkillResponse]
    total: int


class SkillCategoryItem(BaseModel):
    """分类项"""
    id: str | None = None
    code: str
    label: str
    sort_order: int = 0
    is_active: bool = True


class SkillCategoriesResponse(BaseModel):
    """分类列表响应"""
    categories: list[SkillCategoryItem]


class SkillCategoryCreate(BaseModel):
    """创建分类请求"""
    code: str = Field(..., max_length=64, description="分类标识（英文）")
    label: str = Field(..., max_length=128, description="分类显示名（中文）")
    sort_order: int = Field(0, description="排序权重，越小越靠前")


class SkillCategoryUpdate(BaseModel):
    """更新分类请求（所有字段可选）"""
    code: str | None = Field(None, max_length=64)
    label: str | None = Field(None, max_length=128)
    sort_order: int | None = None
    is_active: bool | None = None


class SkillPreviewResponse(BaseModel):
    """预览生成的 SKILL.md 内容"""
    markdown: str


# ── 版本历史 ─────────────────────────────────────────────────


class VersionReviewRequest(BaseModel):
    """版本审核请求"""
    comment: str | None = None


class SkillVersionFileItem(BaseModel):
    """版本附件"""
    id: str
    file_type: str
    file_path: str
    file_name: str
    content: str | None = None
    mime_type: str | None = None
    size: int = 0


class SkillVersionItem(BaseModel):
    """版本列表项"""
    id: str
    version: str
    description: str | None = None
    status: str                        # pending / archived / rejected
    is_current: bool = False           # 是否为当前线上版本（与 skills.version 匹配）
    file_count: int = 0
    reviewer_id: str | None = None
    review_comment: str | None = None
    reviewed_at: str | None = None
    published_at: str | None = None
    created_at: str | None = None


class SkillVersionDetailResponse(BaseModel):
    """版本详情（含完整内容和附件）"""
    id: str
    skill_id: str
    version: str
    content: str
    description: str | None = None
    license: str | None = None
    compatibility: str | None = None
    allowed_tools: str | None = None
    category: str | None = None
    tags: list[str] | None = None
    workflow_timeline: list[WorkflowTimelineStep] = []
    status: str
    files: list[SkillVersionFileItem] = []
    reviewer_id: str | None = None
    review_comment: str | None = None
    reviewed_at: str | None = None
    published_at: str | None = None
    created_at: str | None = None


class SkillVersionListResponse(BaseModel):
    """版本历史列表响应"""
    items: list[SkillVersionItem]
    current_version: str


class PendingVersionSkillItem(BaseModel):
    """含待审核版本的技能摘要"""
    id: str
    name: str
    slug: str
    version: str                       # 当前线上版本
    category: str | None = None
    author_id: str
    pending_version_id: str            # 待审核版本 ID
    pending_version: str               # 待审核版本号
    pending_created_at: str | None = None


class PendingVersionSkillListResponse(BaseModel):
    """含待审核版本的技能列表响应"""
    items: list[PendingVersionSkillItem]
    total: int
