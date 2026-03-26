"""Local file operation endpoints."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from pydantic import BaseModel

from . import OkResponse

from ..server.security import verify_local_token
from ..config import get_settings
from ..rag.indexer import Indexer
from ..utils.logger import get_logger

logger = get_logger(__name__)


class FileInfo(BaseModel):
    name: str
    path: str
    size: int
    is_dir: bool
    modified: float


class FileContentResponse(BaseModel):
    path: str
    content: str


class FileUploadResponse(BaseModel):
    ok: bool
    path: str
    size: int


class FileIndexResponse(BaseModel):
    ok: bool
    path: str
    chunks: int




def _safe_resolve(base: Path, rel: str) -> Path:
    """Resolve *rel* under *base* and ensure it doesn't escape."""
    resolved = (base / rel).resolve()
    if not str(resolved).startswith(str(base.resolve())):
        raise HTTPException(status_code=403, detail="路径越界")
    return resolved


def create_files_router() -> APIRouter:
    router = APIRouter()

    def _data_dir() -> Path:
        return Path(get_settings().sdk_cwd)

    @router.get("/files", response_model=list[FileInfo])
    async def list_files(
        path: str = Query("", description="相对于 data 目录的子路径"),
        _=Depends(verify_local_token),
    ) -> list[FileInfo]:
        base = _data_dir()
        target = _safe_resolve(base, path) if path else base
        if not target.is_dir():
            raise HTTPException(status_code=404, detail="目录不存在")
        result: list[FileInfo] = []
        for entry in sorted(target.iterdir()):
            stat = entry.stat()
            result.append(
                FileInfo(
                    name=entry.name,
                    path=str(entry.relative_to(base)),
                    size=stat.st_size,
                    is_dir=entry.is_dir(),
                    modified=stat.st_mtime,
                )
            )
        return result

    @router.get("/files/read", response_model=FileContentResponse)
    async def read_file(
        path: str = Query(..., description="相对路径"),
        _=Depends(verify_local_token),
    ) -> FileContentResponse:
        target = _safe_resolve(_data_dir(), path)
        if not target.is_file():
            raise HTTPException(status_code=404, detail="文件不存在")
        try:
            content = target.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raise HTTPException(status_code=400, detail="无法以 UTF-8 读取该文件")
        return FileContentResponse(path=path, content=content)

    @router.post("/files/upload", response_model=FileUploadResponse)
    async def upload_file(
        file: UploadFile = File(...),
        dest: str = Query("", description="目标子目录"),
        _=Depends(verify_local_token),
    ) -> FileUploadResponse:
        settings = get_settings()
        max_bytes = settings.max_file_size_mb * 1024 * 1024
        # Pre-check declared size to reject obviously oversized uploads
        # before reading the entire body into memory.
        if file.size is not None and file.size > max_bytes:
            raise HTTPException(
                status_code=400,
                detail=f"文件过大，上限 {settings.max_file_size_mb}MB",
            )
        base = _data_dir()
        dest_dir = _safe_resolve(base, dest) if dest else base / "uploads"
        dest_dir.mkdir(parents=True, exist_ok=True)
        target = dest_dir / (file.filename or "uploaded")
        data = await file.read()
        if len(data) > max_bytes:
            raise HTTPException(
                status_code=400,
                detail=f"文件过大，上限 {settings.max_file_size_mb}MB",
            )
        target.write_bytes(data)
        logger.info("file_uploaded", path=str(target), size=len(data))
        return FileUploadResponse(ok=True, path=str(target.relative_to(base)), size=len(data))

    @router.post("/files/index", response_model=FileIndexResponse)
    async def index_file(
        path: str = Query(..., description="相对路径"),
        _=Depends(verify_local_token),
    ) -> FileIndexResponse:
        """Index a file into the RAG knowledge base (ChromaDB)."""
        base = _data_dir()
        target = _safe_resolve(base, path)
        if not target.is_file():
            raise HTTPException(status_code=404, detail="文件不存在")
        settings = get_settings()
        indexer = Indexer(settings)
        try:
            chunks = await asyncio.to_thread(indexer.index_file, str(target))
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"索引失败: {exc}")
        logger.info("file_indexed_via_api", path=path, chunks=chunks)
        return FileIndexResponse(ok=True, path=path, chunks=chunks)

    @router.delete("/files", response_model=OkResponse)
    async def delete_file(
        path: str = Query(...),
        _=Depends(verify_local_token),
    ) -> OkResponse:
        target = _safe_resolve(_data_dir(), path)
        if not target.exists():
            raise HTTPException(status_code=404, detail="文件不存在")
        if target.is_dir():
            import shutil
            shutil.rmtree(target)
        else:
            target.unlink()
        logger.info("file_deleted", path=path)
        return OkResponse(ok=True)

    return router
