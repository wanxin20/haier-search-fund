"""newclaw — startup entry point.

Usage::

    python -m haier_agent.main
    # or
    newclaw  (if installed as console_script)
"""

from __future__ import annotations

import asyncio
import socket
import threading
import time
import urllib.request
import webbrowser
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from dotenv import load_dotenv
# 优先加载用户持久化配置（打包后也能读到 ~/.newclaw/.env）
# 不存在则由后续 AppSettings 新建，不从任何老目录迁移
import os as _os
_override = (
    _os.environ.get("NEWCLAW_DATA_DIR")
    or _os.environ.get("GOS_DATA_DIR")
    or _os.environ.get("HAIER_DATA_DIR")
)
_user_data_dir = Path(_override) if _override else Path.home() / ".newclaw"
_user_env = _user_data_dir / ".env"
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
from .skills.sync_builtin import sync_builtin_skills
from .utils.logger import get_logger

logger = get_logger(__name__)


def _run_startup() -> None:
    """Synchronous startup tasks: migrations, directory creation, etc."""
    settings = get_settings()

    # Run database migrations
    run_migrations(settings.db_path)
    logger.info("startup_migrations_complete", db=settings.db_path)

    # 首次启动把内置技能（haier_agent/skills/builtin/）同步到 ~/.newclaw/engine/skills/
    # 同步失败只警告不中断启动：技能缺失不应阻塞 Agent 自身运行
    try:
        copied, skipped = sync_builtin_skills()
        if copied or skipped:
            logger.info(
                "startup_builtin_skills_synced",
                copied=copied, skipped=skipped,
            )
    except Exception as exc:
        logger.warning("startup_builtin_skills_sync_failed", error=str(exc))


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
    print(f"\n  newclaw is running at  http://localhost:{settings.port}")
    print(f"  Local token: {token}\n")
    yield
    await pool.shutdown()  # 优雅关闭所有池中 CLI 进程
    logger.info("agent_shutdown")


def create_application() -> FastAPI:
    """Build the full application with lifespan."""
    app = create_app()
    app.router.lifespan_context = lifespan
    return app


def _is_already_running(port: int) -> bool:
    """检测目标端口是否已有 newclaw 实例在跑。

    探测 /health 端点：连接失败 / 超时 / 非 2xx 一律视为"没在跑"。
    用 /health 而非仅端口探测，可以区分同端口的其他服务（拒绝接管）。
    """
    try:
        with urllib.request.urlopen(
            f"http://127.0.0.1:{port}/health", timeout=1
        ) as r:
            return 200 <= r.status < 300
    except Exception:
        return False


def _open_browser_when_ready(url: str, port: int, timeout_s: int = 15) -> None:
    """后台线程轮询端口就绪后再打开浏览器，避免 404 错觉。"""
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with socket.socket() as s:
                s.settimeout(0.2)
                if s.connect_ex(("127.0.0.1", port)) == 0:
                    webbrowser.open(url)
                    return
        except Exception:
            pass
        time.sleep(0.1)


def start() -> None:
    """CLI entry point — start the uvicorn server."""
    settings = get_settings()
    url = f"http://localhost:{settings.port}"

    # 单实例检测：已有实例在跑，直接把浏览器切过去并退出
    # 打包场景下，entry.py 的 mutex 已拦截重复启动；这里兜底处理开发模式或
    # mutex 获取异常降级的场景。
    skip_browser = _os.environ.get("NEWCLAW_SKIP_BROWSER_OPEN") == "1"

    if _is_already_running(settings.port):
        logger.info("already_running_reuse_instance", port=settings.port)
        if not skip_browser:
            try:
                webbrowser.open(url)
            except Exception:
                pass
        return

    app = create_application()

    # 打包场景下 entry.py 已打开 Loading 页，页面 JS 会轮询 /health 并自动跳转，
    # 这里跳过内建的浏览器打开逻辑，避免重复开窗。
    if not skip_browser:
        threading.Thread(
            target=_open_browser_when_ready,
            args=(url, settings.port),
            daemon=True,
        ).start()

    uvicorn.run(
        app,
        host="127.0.0.1",
        port=settings.port,
        log_level="info",
    )


if __name__ == "__main__":
    start()
