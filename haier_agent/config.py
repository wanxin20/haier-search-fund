import os
from pathlib import Path
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings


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
    sdk_cwd: str = ""

    class Config:
        env_prefix = "HAIER_"
        env_file = ".env"
        extra = "ignore"

    def model_post_init(self, __context):  # type: ignore[override]
        base_dir = Path(
            os.environ.get("HAIER_DATA_DIR", Path.home() / ".haier-agent")
        )
        base_dir.mkdir(parents=True, exist_ok=True)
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
