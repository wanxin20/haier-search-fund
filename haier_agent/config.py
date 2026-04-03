import os
from pathlib import Path
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings


def _get_base_dir() -> Path:
    """获取数据根目录：~/.haier-agent（可通过 HAIER_DATA_DIR 覆盖）。"""
    return Path(os.environ.get("HAIER_DATA_DIR", Path.home() / ".haier-agent"))


def _get_env_file() -> str:
    """获取用户级持久化配置文件路径：~/.haier-agent/.env。"""
    return str(_get_base_dir() / ".env")


# ── 首次启动时写入的默认配置模板 ─────────────────────────────────
_DEFAULT_ENV_TEMPLATE = """\
# Haier Agent 配置文件 — 首次启动自动生成
# 修改后重启生效，也可通过 Web 界面的"设置"页面修改（即时生效）
# 取消注释并修改值即可覆盖内置默认值

# Anthropic API Key（必填）
HAIER_ANTHROPIC_API_KEY=

# API 代理地址（可选，留空使用官方地址）
# HAIER_ANTHROPIC_BASE_URL=

# 默认模型（默认: claude-sonnet-4-20250514）
# HAIER_DEFAULT_MODEL=claude-sonnet-4-20250514

# 后端服务地址
# HAIER_SERVER_URL=https://api.haier-agent.com

# 本地服务端口（默认: 8765）
# HAIER_PORT=8765

# SDK 最大对话轮数（默认: 50）
# HAIER_SDK_MAX_TURNS=50

# 文档分块参数
# HAIER_CHUNK_SIZE=512
# HAIER_CHUNK_OVERLAP=64

# 单文件大小上限 MB（默认: 100）
# HAIER_MAX_FILE_SIZE_MB=100

# 日志级别: DEBUG / INFO / WARNING / ERROR（默认: INFO）
# HAIER_LOG_LEVEL=INFO
"""


class AppSettings(BaseSettings):
    """Application-wide settings loaded from env / .env file."""

    db_path: str = ""
    chroma_path: str = ""
    skills_dir: str = ""
    port: int = Field(default=8765, ge=1024, le=65535)
    server_url: str = "https://api.haier-agent.com"
    default_model: str = "claude-sonnet-4-20250514"
    anthropic_api_key: str = ""
    anthropic_base_url: str = ""
    voyage_api_key: str = ""
    log_level: str = "INFO"
    dev: bool = False
    chunk_size: int = 512
    chunk_overlap: int = 64
    max_file_size_mb: int = 100
    # SDK 配置
    sdk_max_turns: int = 50
    sdk_permission_mode: str = "bypassPermissions"
    sdk_cli_path: str = ""
    sdk_cwd: str = ""

    class Config:
        env_prefix = "HAIER_"
        # 使用用户目录下的持久化 .env，打包后同样有效
        env_file = _get_env_file()
        extra = "ignore"

    def model_post_init(self, __context):  # type: ignore[override]
        base_dir = _get_base_dir()
        base_dir.mkdir(parents=True, exist_ok=True)

        # 首次启动：生成默认配置文件，方便用户手动编辑
        env_file = base_dir / ".env"
        if not env_file.exists():
            env_file.write_text(_DEFAULT_ENV_TEMPLATE, encoding="utf-8")

        if not self.db_path:
            self.db_path = str(base_dir / "local.db")
        if not self.chroma_path:
            self.chroma_path = str(base_dir / "chroma")
        if not self.skills_dir:
            self.skills_dir = str(base_dir / "skills")
        Path(self.skills_dir).mkdir(parents=True, exist_ok=True)
        if not self.sdk_cwd:
            self.sdk_cwd = str(base_dir / "data")
        data_dir = Path(self.sdk_cwd)
        data_dir.mkdir(parents=True, exist_ok=True)
        for sub in ("projects", "uploads", "cache"):
            (data_dir / sub).mkdir(exist_ok=True)


@lru_cache
def get_settings() -> AppSettings:
    return AppSettings()
