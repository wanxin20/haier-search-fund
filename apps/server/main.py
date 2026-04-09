"""Haier Search Fund -- FastAPI application entry point."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from apps.server.config import settings
from apps.server.db.session import engine
from apps.server.middleware.audit import AuditMiddleware
from apps.server.middleware.errors import register_exception_handlers
from apps.server.models.base import Base

# Import all routers
from apps.server.routers import (
    admin,
    async_tasks,
    auth,
    config_api,
    files,
    knowledge,
    mcp_services,
    memory,
    projects,
    roles,
    skills,
    sso,
    sync,
    users,
    workflows,
)


def _setup_logging() -> None:
    """配置日志：控制台 + 文件（app.log + error.log），按大小轮转。"""
    import os
    from logging.handlers import RotatingFileHandler

    log_level = logging.DEBUG if settings.debug else logging.INFO
    log_format = "%(asctime)s %(levelname)s %(name)s: %(message)s"
    formatter = logging.Formatter(log_format)

    # 根 logger
    root = logging.getLogger()
    root.setLevel(log_level)

    # 控制台（保持原有行为）
    console = logging.StreamHandler()
    console.setLevel(log_level)
    console.setFormatter(formatter)
    root.addHandler(console)

    # 文件 handlers
    os.makedirs(settings.log_dir, exist_ok=True)

    # app.log — 全部 INFO+ 日志
    app_handler = RotatingFileHandler(
        os.path.join(settings.log_dir, "app.log"),
        maxBytes=settings.log_max_bytes,
        backupCount=settings.log_backup_count,
        encoding="utf-8",
    )
    app_handler.setLevel(logging.INFO)
    app_handler.setFormatter(formatter)
    root.addHandler(app_handler)

    # error.log — 仅 ERROR+ 日志
    err_handler = RotatingFileHandler(
        os.path.join(settings.log_dir, "error.log"),
        maxBytes=settings.log_max_bytes,
        backupCount=settings.log_backup_count,
        encoding="utf-8",
    )
    err_handler.setLevel(logging.ERROR)
    err_handler.setFormatter(formatter)
    root.addHandler(err_handler)


_setup_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application lifespan: create tables on startup, dispose engine on shutdown."""
    logger.info("Starting Haier Search Fund server ...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables ensured.")

    # 启动异步任务队列 Worker
    from apps.server.services.task_handlers import register_all_handlers
    from apps.server.services.task_queue import start_worker, stop_worker

    register_all_handlers()
    start_worker()
    logger.info("TaskQueue Worker started.")

    # 启动 Token 黑名单定时清理任务（每小时清理一次过期记录）
    from apps.server.services.token_cleanup import (
        start_token_cleanup,
        stop_token_cleanup,
    )

    cleanup_task = start_token_cleanup(interval_seconds=600)
    logger.info("Token blacklist cleanup task started.")

    # 启动 IAMA token 定期校验任务（每小时校验一次）
    from apps.server.services.iama_token_check import (
        start_iama_token_check,
        stop_iama_token_check,
    )

    iama_check_task = start_iama_token_check(interval_seconds=3600)
    logger.info("IAMA token check task started.")

    yield

    # 优雅关闭 IAMA token 校验任务
    await stop_iama_token_check(iama_check_task)
    logger.info("IAMA token check task stopped.")

    # 优雅关闭清理任务
    await stop_token_cleanup(cleanup_task)
    logger.info("Token blacklist cleanup task stopped.")

    # 优雅关闭 Worker
    await stop_worker()
    logger.info("TaskQueue Worker stopped.")

    await engine.dispose()
    logger.info("Server shut down.")


app = FastAPI(
    title="Haier Search Fund API",
    version="0.1.0",
    lifespan=lifespan,
    redirect_slashes=False,
)

# ── Middleware (order matters: outermost first) ───────────────

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(AuditMiddleware)

# ── Exception handlers ───────────────────────────────────────

register_exception_handlers(app)

# ── Routers ──────────────────────────────────────────────────

app.include_router(async_tasks.router)
app.include_router(auth.router)
app.include_router(users.router)
app.include_router(roles.router)
app.include_router(projects.router)
app.include_router(files.router)
app.include_router(skills.router)
app.include_router(memory.router)
app.include_router(knowledge.router)
app.include_router(workflows.router)
app.include_router(sync.router)
app.include_router(admin.router)
app.include_router(config_api.router)
app.include_router(mcp_services.router)
app.include_router(sso.router)


@app.get("/")
async def root() -> dict[str, str]:
    return {"service": "Haier Search Fund API", "version": "0.1.0"}
