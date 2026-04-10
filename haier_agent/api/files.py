"""Local file operation endpoints — 按项目隔离。

文件浏览和读取基于项目工作目录：~/.haier-agent/projects/<project_id>/。
上传功能已移除（文件上传走云端 VFS）。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from . import OkResponse, error_response

from ..server.security import verify_local_token
from ..config import get_project_data_dir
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


def create_files_router() -> APIRouter:
    router = APIRouter()

    @router.get("/files")
    async def list_files(
        project_id: str = Query("default", description="项目 ID"),
        path: str = Query("", description="相对于项目目录的子路径"),
        _=Depends(verify_local_token),
    ):
        base = get_project_data_dir(project_id)
        try:
            target = safe_resolve(base, path) if path else base
        except PathTraversalError:
            return error_response(403, "PERMISSION_DENIED", "路径不允许")
        if not target.is_dir():
            return []  # 项目目录尚未创建（Agent 未运行过），返回空列表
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
            content = target.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return error_response(400, "INVALID_FILE_TYPE", "无法以 UTF-8 读取该文件")
        return FileContentResponse(path=path, content=content)

    _MAX_RAW_BYTES = 50 * 1024 * 1024  # 50MB，前端需要全量加载到内存

    @router.get("/files/raw")
    async def raw_file(
        project_id: str = Query("default", description="项目 ID"),
        path: str = Query(..., description="相对路径"),
        _=Depends(verify_local_token),
    ):
        """返回原始二进制文件，用于前端 docx-preview 等库直接渲染。"""
        base = get_project_data_dir(project_id)
        try:
            target = safe_resolve(base, path)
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

    @router.post("/files/open-folder")
    async def open_folder(
        project_id: str = Query("default", description="项目 ID"),
        path: str = Query("", description="相对于项目目录的子路径"),
        _=Depends(verify_local_token),
    ):
        """在系统文件管理器中打开项目工作目录。"""
        base = get_project_data_dir(project_id)
        try:
            target = safe_resolve(base, path) if path else base
        except PathTraversalError:
            return error_response(403, "PERMISSION_DENIED", "路径不允许")
        if not target.is_dir():
            target = target.parent
        if not target.exists():
            target.mkdir(parents=True, exist_ok=True)
        try:
            if sys.platform == "win32":
                # explorer 会自动置顶窗口；os.startfile 不保证前台显示
                subprocess.Popen(["explorer", str(target)])
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(target)])
            else:
                subprocess.Popen(["xdg-open", str(target)])
        except OSError as exc:
            return error_response(500, "OPEN_FOLDER_FAILED", f"无法打开文件夹: {exc}")
        return OkResponse(ok=True)

    @router.delete("/files")
    async def delete_file(
        project_id: str = Query("default", description="项目 ID"),
        path: str = Query(...),
        _=Depends(verify_local_token),
    ):
        base = get_project_data_dir(project_id)
        try:
            target = safe_resolve(base, path)
        except PathTraversalError:
            return error_response(403, "PERMISSION_DENIED", "路径不允许")
        if not target.exists():
            return error_response(404, "RESOURCE_NOT_FOUND", "文件不存在")
        if target.is_dir():
            shutil.rmtree(target)
        else:
            target.unlink()
        logger.info("file_deleted", project_id=project_id, path=path)
        return OkResponse(ok=True)

    return router
