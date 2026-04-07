"""Server configuration loaded from environment / .env file."""

from pydantic_settings import BaseSettings


class ServerSettings(BaseSettings):
    database_url: str = (
        "postgresql+asyncpg://haier_user:sARMq8Y2H8NAzxPk@139.217.226.70:5432/haier_db"
    )
    jwt_secret: str = "h6geuQSvy8dFW98Arzy1PqYcEWmVTVG2"
    jwt_algorithm: str = "HS256"
    jwt_access_expire_minutes: int = 30
    jwt_refresh_expire_days: int = 7
    file_storage_path: str = "/data/files"
    file_storage_backend: str = "local"  # "local" or "minio"
    max_upload_size_mb: int = 100
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = ""
    minio_secret_key: str = ""
    minio_bucket: str = "haier-files"
    minio_secure: bool = False
    cors_origins: list[str] = ["*"]
    debug: bool = False
    # 日志配置
    log_dir: str = "logs"
    log_max_bytes: int = 50 * 1024 * 1024  # 50MB
    log_backup_count: int = 10

    class Config:
        env_prefix = "HAIER_"
        env_file = ".env"
        extra = "ignore"


settings = ServerSettings()
