"""Skills management endpoints — list / install / uninstall."""

from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from . import OkResponse

from ..server.security import verify_local_token
from ..config import get_settings
from ..skills.registry import SkillRegistry
from ..utils.logger import get_logger

logger = get_logger(__name__)


class SkillInfo(BaseModel):
    name: str
    version: str
    description: str
    type: Literal["builtin", "internal", "external"]
    enabled: bool


class InstallRequest(BaseModel):
    source: str  # local path or URL
    name: Optional[str] = None


class SkillInstallResponse(BaseModel):
    ok: bool
    name: str


def create_skills_router() -> APIRouter:
    router = APIRouter()

    def _registry() -> SkillRegistry:
        return SkillRegistry(get_settings().skills_dir)

    @router.get("/skills", response_model=list[SkillInfo])
    async def list_skills(_=Depends(verify_local_token)) -> list[SkillInfo]:
        reg = _registry()
        reg.scan()
        result: list[SkillInfo] = []
        for meta in reg.all():
            result.append(
                SkillInfo(
                    name=meta["name"],
                    version=meta.get("version", "0.0.0"),
                    description=meta.get("description", ""),
                    type=meta.get("type", "internal"),
                    enabled=meta.get("enabled", True),
                )
            )
        return result

    @router.post("/skills/install", response_model=SkillInstallResponse)
    async def install_skill(
        body: InstallRequest,
        _=Depends(verify_local_token),
    ) -> SkillInstallResponse:
        reg = _registry()
        try:
            name = reg.install(body.source, body.name)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        logger.info("skill_installed", skill=name)
        return SkillInstallResponse(ok=True, name=name)

    @router.delete("/skills", response_model=OkResponse)
    async def uninstall_skill(
        name: str = Query(...),
        _=Depends(verify_local_token),
    ) -> OkResponse:
        reg = _registry()
        removed = reg.uninstall(name)
        if not removed:
            raise HTTPException(status_code=404, detail="技能不存在")
        logger.info("skill_uninstalled", skill=name)
        return OkResponse(ok=True)

    return router
