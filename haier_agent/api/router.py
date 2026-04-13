"""Central route registration."""

from fastapi import FastAPI

from .chat import create_chat_router
from .interrupt import create_interrupt_router
from .files import create_files_router
from .skills import create_skills_router
from .health import create_health_router
from .sessions import create_sessions_router
from .parse import create_parse_router
from .workflows import create_workflows_router
from .node import create_node_router
from .settings import create_settings_router
from .mcp import create_mcp_router
from .auth import router as auth_router
from ..server.ws import router as ws_router


def register_routes(app: FastAPI) -> None:
    """Mount all sub-routers onto the application."""
    app.include_router(auth_router, tags=["auth"])
    app.include_router(create_health_router(), tags=["health"])
    app.include_router(create_chat_router(), prefix="/agent", tags=["chat"])
    app.include_router(create_interrupt_router(), prefix="/agent", tags=["interrupt"])
    app.include_router(create_files_router(), prefix="/agent", tags=["files"])
    app.include_router(create_skills_router(), prefix="/agent", tags=["skills"])
    app.include_router(create_sessions_router(), prefix="/agent", tags=["sessions"])
    app.include_router(create_parse_router(), prefix="/agent", tags=["files"])
    app.include_router(create_workflows_router(), prefix="/agent", tags=["workflows"])
    app.include_router(create_node_router(), prefix="/agent", tags=["node"])
    app.include_router(create_settings_router(), prefix="/agent", tags=["settings"])
    app.include_router(create_mcp_router(), prefix="/agent", tags=["mcp"])
    app.include_router(ws_router, tags=["ws"])
