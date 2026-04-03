"""POST /agent/files/parse — parse any supported file to text."""

from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel

from . import error_response
from ..server.security import verify_local_token
from ..config import get_project_data_dir
from ..parsers import parse_file
from ..utils.logger import get_logger
from ..utils.path import safe_resolve, PathTraversalError

logger = get_logger(__name__)

MAX_PARSE_CHARS = 50_000


class ParseResponse(BaseModel):
    path: str
    content: str
    truncated: bool


def create_parse_router() -> APIRouter:
    router = APIRouter()

    @router.post("/files/parse")
    async def parse_file_endpoint(
        project_id: str = Query("default", description="项目 ID"),
        path: str = Query(..., description="相对路径"),
        _=Depends(verify_local_token),
    ):
        base = get_project_data_dir(project_id)
        try:
            target = safe_resolve(base, path)
        except PathTraversalError:
            return error_response(403, "PERMISSION_DENIED", "路径不允许")
        if not target.is_file():
            return error_response(404, "RESOURCE_NOT_FOUND", "文件不存在")
        try:
            text = await asyncio.to_thread(parse_file, str(target))
        except Exception as exc:
            return error_response(400, "VALIDATION_ERROR", f"解析失败: {exc}")
        truncated = len(text) > MAX_PARSE_CHARS
        if truncated:
            text = text[:MAX_PARSE_CHARS]
        logger.info("file_parsed", path=path, chars=len(text), truncated=truncated)
        return ParseResponse(path=path, content=text, truncated=truncated)

    return router
