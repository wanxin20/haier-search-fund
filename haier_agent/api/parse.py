"""POST /agent/files/parse — parse any supported file to text."""

from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel

from ..server.security import verify_local_token
from ..config import get_settings
from ..rag.parsers import parse_file
from ..utils.logger import get_logger

logger = get_logger(__name__)

MAX_PARSE_CHARS = 50_000


class ParseResponse(BaseModel):
    path: str
    content: str
    truncated: bool


def _safe_resolve(base: Path, rel: str) -> Path:
    resolved = (base / rel).resolve()
    if not str(resolved).startswith(str(base.resolve())):
        raise HTTPException(status_code=403, detail="路径越界")
    return resolved


def create_parse_router() -> APIRouter:
    router = APIRouter()

    @router.post("/files/parse", response_model=ParseResponse)
    async def parse_file_endpoint(
        path: str = Query(..., description="相对路径"),
        _=Depends(verify_local_token),
    ) -> ParseResponse:
        base = Path(get_settings().sdk_cwd)
        target = _safe_resolve(base, path)
        if not target.is_file():
            raise HTTPException(status_code=404, detail="文件不存在")
        try:
            text = await asyncio.to_thread(parse_file, str(target))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"解析失败: {exc}")
        truncated = len(text) > MAX_PARSE_CHARS
        if truncated:
            text = text[:MAX_PARSE_CHARS]
        logger.info("file_parsed", path=path, chars=len(text), truncated=truncated)
        return ParseResponse(path=path, content=text, truncated=truncated)

    return router
