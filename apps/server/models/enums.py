"""Enum definitions for all models.

使用 StrEnum 确保枚举值为字符串，数据库存储不变（VARCHAR），
同时提供类型安全和自动校验能力。
"""

from enum import StrEnum


# ── 用户相关 ──────────────────────────────────────────────────

class UserRole(StrEnum):
    """用户角色，权限从高到低：super_admin > admin > developer > user（与 conventions.json 一致）"""
    SUPER_ADMIN = "super_admin"  # 系统最高权限，可管理全局配置
    ADMIN = "admin"              # 管理员，用户管理、技能审核、系统监控
    DEVELOPER = "developer"      # 开发者，可上传和管理技能
    USER = "user"                # 普通用户，使用 Agent、管理项目和文件


class UserStatus(StrEnum):
    """用户账号状态"""
    ACTIVE = "active"       # 正常使用
    DISABLED = "disabled"   # 已禁用


# ── 项目相关 ──────────────────────────────────────────────────

class ProjectStage(StrEnum):
    """搜索基金项目生命周期阶段（与 project_stages.json 一致）"""
    RESEARCH = "research"                    # 立项调研
    SCREENING = "screening"                  # 初筛通过
    DUE_DILIGENCE = "due_diligence"          # 深度尽调
    INVESTMENT_REVIEW = "investment_review"   # 投决会审
    SIGNING = "signing"                      # 签约交割
    POST_INVESTMENT = "post_investment"       # 投后管理


# ── 技能商店相关 ──────────────────────────────────────────────

class SkillStatus(StrEnum):
    """技能发布状态，生命周期：draft → submitted → published/archived"""
    DRAFT = "draft"         # 草稿，可编辑
    SUBMITTED = "submitted" # 已提交审核，等待审批
    PUBLISHED = "published" # 已发布，可被安装使用
    ARCHIVED = "archived"   # 已归档，不再可用


class ReviewStatus(StrEnum):
    """技能审核结果"""
    PENDING = "pending"     # 待审核
    APPROVED = "approved"   # 审核通过
    REJECTED = "rejected"   # 审核拒绝


# ── 工作流相关 ────────────────────────────────────────────────

class WorkflowStatus(StrEnum):
    """工作流运行状态"""
    DRAFT = "draft"         # 草稿，未激活
    ACTIVE = "active"       # 运行中
    PAUSED = "paused"       # 已暂停
    ARCHIVED = "archived"   # 已归档


class TriggerType(StrEnum):
    """工作流触发方式"""
    MANUAL = "manual"       # 手动触发
    SCHEDULE = "schedule"   # 定时触发
    EVENT = "event"         # 事件驱动触发


# ── 记忆系统相关 ──────────────────────────────────────────────

class MemoryCategory(StrEnum):
    """记忆分类"""
    GENERAL = "general"     # 通用记忆
    KNOWLEDGE = "knowledge" # 知识库索引锚点


class ContentType(StrEnum):
    """知识库内容类型"""
    TEXT = "text"                        # 文本分块
    IMAGE = "image"                      # 图片
    VIDEO = "video"                      # 视频整体
    VIDEO_FRAME = "video_frame"          # 视频关键帧
    AUDIO_TRANSCRIPT = "audio_transcript"  # 音频转写


class IndexStatus(StrEnum):
    """文件索引状态"""
    PENDING = "pending"         # 等待索引
    PROCESSING = "processing"   # 索引中
    COMPLETED = "completed"     # 索引完成
    FAILED = "failed"           # 索引失败


# ── 系统管理相关 ──────────────────────────────────────────────

class AnnouncementCategory(StrEnum):
    """公告类别"""
    INFO = "info"           # 普通信息
    WARNING = "warning"     # 警告
    CRITICAL = "critical"   # 紧急/重要


class ConfigCategory(StrEnum):
    """系统配置分类"""
    GENERAL = "general"     # 通用配置（仅管理端可见）
    CLIENT = "client"       # 客户端配置（无需登录即可获取）


# ── 安全扫描相关 ──────────────────────────────────────────────

class ScanSeverity(StrEnum):
    """代码安全扫描问题严重等级"""
    WARNING = "warning"     # 警告，可能存在风险
    ERROR = "error"         # 错误，存在安全隐患
    CRITICAL = "critical"   # 严重，存在高危漏洞


class RiskLevel(StrEnum):
    """代码扫描整体风险等级"""
    NONE = "none"           # 无风险
    WARNING = "warning"     # 低风险
    ERROR = "error"         # 中风险
    CRITICAL = "critical"   # 高风险，禁止发布
