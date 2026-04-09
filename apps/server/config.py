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
    # ── IAMA 统一身份认证配置 ─────────────────────────────────
    iama_env: str = "prod"  # test / prod，切换环境自动选择对应域名
    iama_test_login_host: str = "https://iam-test.haier.net"
    iama_test_auth_host: str = "https://iam-test.haier.net/api"
    iama_test_client_id: str = "bff061da31270ee2f81c4d237c1bf268"
    iama_test_client_secret: str = "34aebccd28dde23d3f6f8fd288616f3e"
    iama_prod_login_host: str = "https://iama.haier.net"
    iama_prod_auth_host: str = "https://iama.haier.net/api"
    iama_prod_client_id: str = "bff061da31270ee2f81c4d237c1bf268"
    iama_prod_client_secret: str = "34aebccd28dde23d3f6f8fd288616f3e"
    # 日志配置
    log_dir: str = "logs"
    log_max_bytes: int = 50 * 1024 * 1024  # 50MB
    log_backup_count: int = 10

    class Config:
        env_prefix = "HAIER_"
        env_file = ".env"
        extra = "ignore"


settings = ServerSettings()
