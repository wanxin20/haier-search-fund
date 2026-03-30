"""Skills listing & extract endpoint — scans ~/.claude/skills/ for SKILL.md skills."""

from __future__ import annotations

import io
import zipfile
from typing import Literal

from fastapi import APIRouter, Depends, File, UploadFile
from pydantic import BaseModel

from ..server.security import verify_local_token
from ..skills.loader import _CLAUDE_SKILLS_DIR, scan_claude_skills_dir
from ..skills.registry import SkillRegistry
from ..utils.logger import get_logger

logger = get_logger(__name__)

# 单个技能包最大 50 MB，防止内存溢出
_MAX_EXTRACT_BYTES = 50 * 1024 * 1024


class SkillInfo(BaseModel):
    name: str
    version: str
    description: str
    type: Literal["skill"]
    enabled: bool


class ExtractResponse(BaseModel):
    ok: bool
    name: str = ""
    message: str = ""


def create_skills_router() -> APIRouter:
    router = APIRouter()

    @router.get("/skills", response_model=list[SkillInfo])
    async def list_skills(_=Depends(verify_local_token)) -> list[SkillInfo]:
        reg = SkillRegistry()
        reg.scan()
        return [
            SkillInfo(
                name=meta["name"],
                version=meta.get("version", "1.0.0"),
                description=meta.get("description", ""),
                type="skill",
                enabled=meta.get("enabled", True),
            )
            for meta in reg.all()
        ]

    @router.post("/skills/install", response_model=ExtractResponse)
    async def install_skill(
        file: UploadFile = File(...),
        _=Depends(verify_local_token),
    ) -> ExtractResponse:
        """接收前端从云端下载的技能 zip 包，解压到 ~/.claude/skills/ 目录。"""
        content = await file.read()

        if len(content) > _MAX_EXTRACT_BYTES:
            return ExtractResponse(ok=False, message="技能包超过 50 MB 限制")

        try:
            _CLAUDE_SKILLS_DIR.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                top_dirs = {name.split("/")[0] for name in zf.namelist() if "/" in name}
                if len(top_dirs) == 1:
                    skill_name = top_dirs.pop()
                else:
                    skill_name = file.filename or "unknown"
                    logger.warning("skill_zip_multi_root", roots=top_dirs)
                zf.extractall(_CLAUDE_SKILLS_DIR)
        except (zipfile.BadZipFile, OSError) as exc:
            logger.error("skill_extract_error", error=str(exc))
            return ExtractResponse(ok=False, message=f"解压失败: {exc}")

        scan_claude_skills_dir(force=True)
        logger.info("skill_installed", name=skill_name)
        return ExtractResponse(ok=True, name=skill_name, message="安装成功")

    return router
