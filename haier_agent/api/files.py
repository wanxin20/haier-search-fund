"""Local file operation endpoints."""

from __future__ import annotations

import asyncio
from pathlib import Path

from fastapi import APIRouter, Depends, UploadFile, File, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import OkResponse, error_response

from ..server.security import verify_local_token
from ..config import get_settings
from ..rag.indexer import Indexer
from ..utils.logger import get_logger
from ..utils.path import safe_resolve, PathTraversalError

logger = get_logger(__name__)

# 二进制文件 MIME 映射（前端直接渲染，不走 UTF-8 read）
_BINARY_MIME: dict[str, str] = {
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".pdf": "application/pdf",
}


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


def create_files_router() -> APIRouter:
    router = APIRouter()

    def _data_dir() -> Path:
        return Path(get_settings().sdk_cwd)

    @router.get("/files")
    async def list_files(
        path: str = Query("", description="相对于 data 目录的子路径"),
        _=Depends(verify_local_token),
    ):
        base = _data_dir()
        try:
            target = safe_resolve(base, path) if path else base
        except PathTraversalError:
            return error_response(403, "PERMISSION_DENIED", "路径不允许")
        if not target.is_dir():
            return error_response(404, "RESOURCE_NOT_FOUND", "目录不存在")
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

    @router.get("/files/read")
    async def read_file(
        path: str = Query(..., description="相对路径"),
        _=Depends(verify_local_token),
    ):
        try:
            target = safe_resolve(_data_dir(), path)
        except PathTraversalError:
            return error_response(403, "PERMISSION_DENIED", "路径不允许")
        if not target.is_file():
            return error_response(404, "RESOURCE_NOT_FOUND", "文件不存在")
        try:
            content = target.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return error_response(400, "INVALID_FILE_TYPE", "无法以 UTF-8 读取该文件")
        return FileContentResponse(path=path, content=content)

    _MAX_RAW_BYTES = 50 * 1024 * 1024  # 50MB，前端需要全量加载到内存

    @router.get("/files/raw")
    async def raw_file(
        path: str = Query(..., description="相对路径"),
        _=Depends(verify_local_token),
    ):
        """返回原始二进制文件，用于前端 docx-preview 等库直接渲染。"""
        try:
            target = safe_resolve(_data_dir(), path)
        except PathTraversalError:
            return error_response(403, "PERMISSION_DENIED", "路径不允许")
        if not target.is_file():
            return error_response(404, "RESOURCE_NOT_FOUND", "文件不存在")
        if target.stat().st_size > _MAX_RAW_BYTES:
            return error_response(400, "FILE_TOO_LARGE", "文件过大，无法预览")
        mime = _BINARY_MIME.get(target.suffix.lower(), "application/octet-stream")
        return FileResponse(
            path=str(target),
            media_type=mime,
            filename=target.name,
        )

    @router.post("/files/upload")
    async def upload_file(
        file: UploadFile = File(...),
        dest: str = Query("", description="目标子目录"),
        _=Depends(verify_local_token),
    ):
        settings = get_settings()
        max_bytes = settings.max_file_size_mb * 1024 * 1024
        # Pre-check declared size to reject obviously oversized uploads
        # before reading the entire body into memory.
        if file.size is not None and file.size > max_bytes:
            return error_response(
                400,
                "FILE_TOO_LARGE",
                f"文件过大，上限 {settings.max_file_size_mb}MB",
            )
        base = _data_dir()
        try:
            dest_dir = safe_resolve(base, dest) if dest else base / "uploads"
        except PathTraversalError:
            return error_response(403, "PERMISSION_DENIED", "路径不允许")
        dest_dir.mkdir(parents=True, exist_ok=True)
        target = dest_dir / (file.filename or "uploaded")
        data = await file.read()
        if len(data) > max_bytes:
            return error_response(
                400,
                "FILE_TOO_LARGE",
                f"文件过大，上限 {settings.max_file_size_mb}MB",
            )
        target.write_bytes(data)
        logger.info("file_uploaded", path=str(target), size=len(data))
        return FileUploadResponse(ok=True, path=str(target.relative_to(base)), size=len(data))

    @router.post("/files/index")
    async def index_file(
        path: str = Query(..., description="相对路径"),
        _=Depends(verify_local_token),
    ):
        """Index a file into the RAG knowledge base (ChromaDB)."""
        base = _data_dir()
        try:
            target = safe_resolve(base, path)
        except PathTraversalError:
            return error_response(403, "PERMISSION_DENIED", "路径不允许")
        if not target.is_file():
            return error_response(404, "RESOURCE_NOT_FOUND", "文件不存在")
        settings = get_settings()
        indexer = Indexer(settings)
        try:
            chunks = await asyncio.to_thread(indexer.index_file, str(target))
        except Exception as exc:
            return error_response(400, "VALIDATION_ERROR", f"索引失败: {exc}")
        logger.info("file_indexed_via_api", path=path, chunks=chunks)
        return FileIndexResponse(ok=True, path=path, chunks=chunks)

    @router.delete("/files")
    async def delete_file(
        path: str = Query(...),
        _=Depends(verify_local_token),
    ):
        try:
            target = safe_resolve(_data_dir(), path)
        except PathTraversalError:
            return error_response(403, "PERMISSION_DENIED", "路径不允许")
        if not target.exists():
            return error_response(404, "RESOURCE_NOT_FOUND", "文件不存在")
        if target.is_dir():
            import shutil
            shutil.rmtree(target)
        else:
            target.unlink()
        logger.info("file_deleted", path=path)
        return OkResponse(ok=True)

    return router
