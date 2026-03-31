"""GET /health — lightweight liveness check."""

import time
import os

from fastapi import APIRouter
from pydantic import BaseModel


_start_time = time.time()

# Bootstrap psutil CPU sampling so the first call returns a meaningful value
try:
    import psutil as _psutil
    _psutil.cpu_percent(interval=None)
except ImportError:
    pass


class HealthResponse(BaseModel):
    status: str
    version: str
    uptime_seconds: int
    memory_mb: float
    cpu_percent: float
    server_url: str = ""


def create_health_router() -> APIRouter:
    router = APIRouter()

    @router.get("/health", response_model=HealthResponse)
    async def health():
        from .. import __version__
        from ..config import get_settings

        try:
            import psutil
            proc = psutil.Process()
            memory_mb = round(proc.memory_info().rss / 1024 / 1024, 1)
            cpu_percent = psutil.cpu_percent(interval=0)
        except ImportError:
            memory_mb = 0.0
            cpu_percent = 0.0

        return HealthResponse(
            status="ok",
            version=__version__,
            uptime_seconds=int(time.time() - _start_time),
            memory_mb=memory_mb,
            cpu_percent=cpu_percent,
            server_url=get_settings().server_url,
        )

    return router
