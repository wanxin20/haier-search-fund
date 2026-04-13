"""Enum definitions for all models.

使用 StrEnum 确保枚举值为字符串，数据库存储不变（VARCHAR），
同时提供类型安全和自动校验能力。
"""

from enum import StrEnum


# ── 用户相关 ──────────────────────────────────────────────────

class AuthSource(StrEnum):
    """用户认证来源"""
    LOCAL = "local"   # 本地注册的用户
    IAMA = "iama"     # 海尔统一身份认证用户


class UserRole(StrEnum):
    """用户角色，权限从高到低：super_admin > admin > group_leader > developer > user（与 conventions.json 一致）"""
    SUPER_ADMIN = "super_admin"      # 系统最高权限，可管理全局配置
    ADMIN = "admin"                  # 管理员，用户管理、技能审核、系统监控
    GROUP_LEADER = "group_leader"    # 组长，可创建项目、管理成员
    DEVELOPER = "developer"          # 开发者，可上传和管理技能
    USER = "user"                    # 普通用户，使用 Agent、管理项目和文件


class UserStatus(StrEnum):
    """用户账号状态"""
    ACTIVE = "active"       # 正常使用
    DISABLED = "disabled"   # 已禁用


# ── 项目成员相关 ──────────────────────────────────────────────

class ProjectMemberRole(StrEnum):
    """项目成员角色：owner 为组长（创建者），member 为被邀请成员"""
    OWNER = "owner"   # 项目组长，拥有项目管理权限
    MEMBER = "member" # 普通成员，可读写项目内容


# ── 文件可见性 ────────────────────────────────────────────────

class FileVisibility(StrEnum):
    """文件可见性"""
    PERSONAL = "personal"  # 仅上传者可见
    PROJECT = "project"    # 项目成员均可见


# ── 项目相关 ──────────────────────────────────────────────────

class ProjectStage(StrEnum):
    """搜索基金项目生命周期阶段（与 project_stages.json 一致）"""
    PRE_INVESTMENT = "pre_investment"         # 投前
    IN_INVESTMENT = "in_investment"           # 投中
    POST_INVESTMENT = "post_investment"       # 投后
    CLOSED = "closed"                        # 项目结束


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


# ── 异步任务相关 ──────────────────────────────────────────────

class AsyncTaskStatus(StrEnum):
    """异步任务执行状态"""
    PENDING = "pending"         # 等待执行
    RUNNING = "running"         # 执行中
    COMPLETED = "completed"     # 执行成功
    FAILED = "failed"           # 执行失败（已达最大重试次数）
    CANCELLED = "cancelled"     # 已取消


class AsyncTaskType(StrEnum):
    """异步任务类型标识 — 新增任务类型在此扩展"""
    TIMELINE_GENERATE = "timeline_generate"  # 技能时间线生成（LLM）
    FILE_INDEX = "file_index"                # 文件知识库索引（embedding）


# ── 技能版本相关 ──────────────────────────────────────────────

class SkillVersionStatus(StrEnum):
    """技能版本状态"""
    PENDING = "pending"    # 待审核（新上传，未生效）
    ARCHIVED = "archived"  # 历史版本（已被新版本替代）
    REJECTED = "rejected"  # 已驳回


# ── 技能附件相关 ──────────────────────────────────────────────

class SkillFileType(StrEnum):
    """技能附件类型（对应 Agent Skills 标准目录结构）"""
    SCRIPT = "script"         # 可执行脚本（scripts/ 目录）
    REFERENCE = "reference"   # 参考文档（references/ 目录）
    ASSET = "asset"           # 模板/配置资源（assets/ 目录）


# ── MCP 服务相关 ──────────────────────────────────────────────

class McpServiceType(StrEnum):
    """MCP 服务连接类型"""
    SSE = "sse"                          # HTTP Server-Sent Events（旧版传输）
    STREAMABLE_HTTP = "streamable_http"  # MCP 2025-03-26 Streamable HTTP 传输
    STDIO = "stdio"                      # 子进程标准输入输出
