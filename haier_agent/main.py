"""Haier Agent — startup entry point.

Usage::

    python -m haier_agent.main
    # or
    haier-agent  (if installed as console_script)
"""

from __future__ import annotations

import asyncio
import webbrowser
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from dotenv import load_dotenv
# 优先加载用户持久化配置（打包后也能读到 ~/.haier-agent/.env）
import os as _os
_user_env = Path(_os.environ.get("HAIER_DATA_DIR", Path.home() / ".haier-agent")) / ".env"
load_dotenv(_user_env, override=False)
# 开发模式下兼容项目根目录的 .env
load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)

import uvicorn
from fastapi import FastAPI

from .config import get_settings
from .db.sqlite import run_migrations
from .engine.client_pool import pool
from .server.app import create_app
from .server.security import get_local_token
from .utils.logger import get_logger

logger = get_logger(__name__)


def _run_startup() -> None:
    """Synchronous startup tasks: migrations, directory creation, etc."""
    settings = get_settings()

    # Run database migrations
    run_migrations(settings.db_path)
    logger.info("startup_migrations_complete", db=settings.db_path)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application lifespan: run startup/shutdown hooks."""
    _run_startup()
    pool.start()  # 启动客户端连接池后台清理任务
    settings = get_settings()
    token = get_local_token()
    logger.info(
        "agent_started",
        port=settings.port,
        model=settings.default_model,
    )
    print(f"\n  Haier Agent is running at  http://localhost:{settings.port}")
    print(f"  Local token: {token}\n")
    yield
    await pool.shutdown()  # 优雅关闭所有池中 CLI 进程
    logger.info("agent_shutdown")


def create_application() -> FastAPI:
    """Build the full application with lifespan."""
    app = create_app()
    app.router.lifespan_context = lifespan
    return app


def start() -> None:
    """CLI entry point — start the uvicorn server."""
    settings = get_settings()
    app = create_application()

    # Optionally open the browser
    url = f"http://localhost:{settings.port}"
    try:
        webbrowser.open(url)
    except Exception:
        pass

    uvicorn.run(
        app,
        host="127.0.0.1",
        port=settings.port,
        log_level="info",
    )


if __name__ == "__main__":
    start()
