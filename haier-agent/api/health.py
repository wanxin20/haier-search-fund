"""GET /health — lightweight liveness check."""

from fastapi import APIRouter
from pydantic import BaseModel


class HealthResponse(BaseModel):
    status: str
    version: str


def create_health_router() -> APIRouter:
    router = APIRouter()

    @router.get("/health", response_model=HealthResponse)
    async def health():
        from .. import __version__

        return HealthResponse(status="ok", version=__version__)

    return router
