"""Skills listing & extract endpoint — scans ~/.gos-agent/engine/skills/ for SKILL.md skills."""

from __future__ import annotations

import io
import re
import zipfile
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel

from ..server.security import verify_local_token
from ..skills.loader import (
    SKILL_MD_FILENAME,
    _CLAUDE_SKILLS_DIR,
    scan_claude_skills_dir,
)
from ..skills.registry import SkillRegistry
from ..utils.logger import get_logger
from ..utils.path import PathTraversalError, safe_resolve

logger = get_logger(__name__)

# 单个技能包最大 50 MB，防止内存溢出
_MAX_EXTRACT_BYTES = 50 * 1024 * 1024
# 单个文件读/写上限 1 MB — 防止把巨型文件一次性塞进 JSON 响应或吞掉磁盘
_MAX_FILE_BYTES = 1 * 1024 * 1024


_SLUG_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$")


class SkillInfo(BaseModel):
    name: str
    slug: str = ""
    version: str
    description: str
    type: Literal["skill"]
    enabled: bool


class SkillContent(BaseModel):
    slug: str
    content: str
    exists: bool


class SkillFileContent(BaseModel):
    """技能目录下任一文件的内容（用于附件查看/编辑）。

    非文本（二进制）或超过 _MAX_FILE_BYTES 的文件仅返回元信息，content 留空；
    truncated=True 表示读取被截断，前端应提示用户这不是完整内容。
    """
    slug: str
    path: str
    content: str = ""
    exists: bool = False
    is_text: bool = True
    size: int = 0
    truncated: bool = False


class ExtractResponse(BaseModel):
    ok: bool
    name: str = ""
    message: str = ""


class CreateSkillBody(BaseModel):
    """直接创建本地技能（无需打包）"""
    slug: str
    content: str


class SaveSkillFileBody(BaseModel):
    """保存技能附件文件。"""
    path: str
    content: str


def create_skills_router() -> APIRouter:
    router = APIRouter()

    @router.get("/skills", response_model=list[SkillInfo])
    async def list_skills(_=Depends(verify_local_token)) -> list[SkillInfo]:
        reg = SkillRegistry()
        reg.scan()
        return [
            SkillInfo(
                name=meta["name"],
                slug=meta.get("slug", ""),
                version=meta.get("version", "0.0.0"),
                description=meta.get("description", ""),
                type="skill",
                enabled=meta.get("enabled", True),
            )
            for meta in reg.all()
        ]

    @router.get("/skills/{slug}/content", response_model=SkillContent)
    async def get_skill_content(
        slug: str,
        _=Depends(verify_local_token),
    ) -> SkillContent:
        """读取本地技能 SKILL.md 全文（用于编辑）。"""
        if not _SLUG_RE.match(slug):
            raise HTTPException(status_code=400, detail="非法的 slug")
        path = _CLAUDE_SKILLS_DIR / slug / "SKILL.md"
        if not path.is_file():
            return SkillContent(slug=slug, content="", exists=False)
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            logger.warning("skill_content_read_error", slug=slug, error=str(exc))
            raise HTTPException(status_code=500, detail=f"读取失败: {exc}") from exc
        return SkillContent(slug=slug, content=text, exists=True)

    @router.post("/skills/install", response_model=ExtractResponse)
    async def install_skill(
        file: UploadFile = File(...),
        _=Depends(verify_local_token),
    ) -> ExtractResponse:
        """接收前端从云端下载的技能 zip 包，解压到 engine/skills/ 目录。"""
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

    @router.post("/skills/create", response_model=ExtractResponse)
    async def create_skill_direct(
        body: CreateSkillBody,
        _=Depends(verify_local_token),
    ) -> ExtractResponse:
        """直接创建本地技能 — 将 SKILL.md 写入 engine/skills/{slug}/，无需打包。"""
        try:
            skill_dir = _CLAUDE_SKILLS_DIR / body.slug
            skill_dir.mkdir(parents=True, exist_ok=True)
            (skill_dir / "SKILL.md").write_text(body.content, encoding="utf-8")
            scan_claude_skills_dir(force=True)
            logger.info("skill_created_direct", name=body.slug)
            return ExtractResponse(ok=True, name=body.slug, message="本地安装成功")
        except OSError as exc:
            logger.error("skill_create_error", error=str(exc))
            return ExtractResponse(ok=False, message=f"创建失败: {exc}")

    def _resolve_skill_file(slug: str, rel_path: str) -> tuple[Path, str]:
        """将 slug + 相对路径解析为安全的绝对路径。

        返回 (target, normalized_path)。防御路径穿越：解析后必须仍位于该技能目录内。
        """
        if not _SLUG_RE.match(slug):
            raise HTTPException(status_code=400, detail="非法的 slug")
        if not rel_path or not rel_path.strip():
            raise HTTPException(status_code=400, detail="path 不能为空")
        normalized = rel_path.replace("\\", "/").lstrip("/")
        if ".." in normalized.split("/"):
            raise HTTPException(status_code=400, detail="path 不允许包含 ..")
        try:
            target = safe_resolve(_CLAUDE_SKILLS_DIR / slug, normalized)
        except PathTraversalError as exc:
            raise HTTPException(status_code=400, detail="path 越界") from exc
        return target, normalized

    @router.get("/skills/{slug}/file", response_model=SkillFileContent)
    async def get_skill_file(
        slug: str,
        path: str,
        _=Depends(verify_local_token),
    ) -> SkillFileContent:
        """读取本地技能目录下任一文件（用于附件查看/编辑）。"""
        target, normalized = _resolve_skill_file(slug, path)
        if not target.is_file():
            return SkillFileContent(slug=slug, path=normalized, exists=False)
        try:
            size = target.stat().st_size
        except OSError:
            size = 0
        # 文件过大：只取头 _MAX_FILE_BYTES，并打 truncated 标
        if size > _MAX_FILE_BYTES:
            try:
                with target.open("r", encoding="utf-8") as fh:
                    text = fh.read(_MAX_FILE_BYTES)
            except (UnicodeDecodeError, OSError):
                return SkillFileContent(
                    slug=slug, path=normalized, exists=True,
                    is_text=False, size=size,
                )
            return SkillFileContent(
                slug=slug, path=normalized, content=text, exists=True,
                is_text=True, size=size, truncated=True,
            )
        try:
            text = target.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            return SkillFileContent(
                slug=slug, path=normalized, exists=True, is_text=False, size=size,
            )
        return SkillFileContent(
            slug=slug, path=normalized, content=text, exists=True,
            is_text=True, size=size,
        )

    @router.post("/skills/{slug}/file", response_model=ExtractResponse)
    async def save_skill_file(
        slug: str,
        body: SaveSkillFileBody,
        _=Depends(verify_local_token),
    ) -> ExtractResponse:
        """保存/创建技能目录下的文件内容。"""
        if len(body.content.encode("utf-8")) > _MAX_FILE_BYTES:
            raise HTTPException(status_code=413, detail="文件超过 1 MB 限制")
        target, normalized = _resolve_skill_file(slug, body.path)
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(body.content, encoding="utf-8")
        except OSError as exc:
            logger.error("skill_file_save_error", slug=slug, path=normalized, error=str(exc))
            return ExtractResponse(ok=False, message=f"保存失败: {exc}")
        # frontmatter 依赖 SKILL.md 头部内容，保存后必须失效扫描缓存
        if normalized == SKILL_MD_FILENAME:
            scan_claude_skills_dir(force=True)
        logger.info("skill_file_saved", slug=slug, path=normalized)
        return ExtractResponse(ok=True, name=normalized, message="保存成功")

    return router
