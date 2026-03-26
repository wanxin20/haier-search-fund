"""Haier Search Fund -- FastAPI application entry point."""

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
    auth,
    config_api,
    files,
    knowledge,
    memory,
    projects,
    roles,
    skills,
    sync,
    users,
    workflows,
    workspaces,
)

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Application lifespan: create tables on startup, dispose engine on shutdown."""
    logger.info("Starting Haier Search Fund server ...")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables ensured.")
    yield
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

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(roles.router)
app.include_router(workspaces.router)
app.include_router(projects.router)
app.include_router(files.router)
app.include_router(skills.router)
app.include_router(memory.router)
app.include_router(knowledge.router)
app.include_router(workflows.router)
app.include_router(sync.router)
app.include_router(admin.router)
app.include_router(config_api.router)


@app.get("/")
async def root() -> dict[str, str]:
    return {"service": "Haier Search Fund API", "version": "0.1.0"}
