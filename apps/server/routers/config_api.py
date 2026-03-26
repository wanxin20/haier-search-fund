"""Client configuration endpoint: serves runtime config to clients."""

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.errors import NotFoundError
from apps.server.models.config import SystemConfig
from apps.server.models.enums import ConfigCategory
from apps.server.schemas.config_api import ConfigKeyValue

router = APIRouter(prefix="/api/config", tags=["config"])


@router.get("/")
async def get_client_config(db: AsyncSession = Depends(get_db)) -> dict[str, object]:
    """Return all system config entries tagged as client-facing.

    No authentication required -- clients need this config before login.
    """
    result = await db.execute(
        select(SystemConfig).where(SystemConfig.category == ConfigCategory.CLIENT)
    )
    items = result.scalars().all()
    return {
        c.key: c.value
        for c in items
    }


@router.get("/{key}")
async def get_config_by_key(key: str, db: AsyncSession = Depends(get_db)) -> ConfigKeyValue:
    """Return a single config value by key."""
    result = await db.execute(select(SystemConfig).where(SystemConfig.key == key))
    cfg = result.scalar_one_or_none()
    if not cfg:
        raise NotFoundError(f"Config key '{key}' not found")
    return ConfigKeyValue(key=cfg.key, value=cfg.value)
