"""File management routes: upload, download, tree, directory, delete.

路径风格与 03-服务端接口与数据库.md 保持一致。
"""

import os
from uuid import UUID

from fastapi import APIRouter, Depends, Query, UploadFile, File as FastAPIFile
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.config import settings
from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.middleware.errors import AppError
from apps.server.models.user import User
from apps.server.services.file_service import FileService
from apps.server.storage.local import LocalFileStorage
from apps.server.schemas.file import (
    DirectoryCreate, DirectoryResponse, FileUploadResponse, FileTreeNode,
)
from apps.server.schemas.common import MessageResponse

router = APIRouter(prefix="/api/files", tags=["files"])

# Initialise the file service with the configured storage backend
_storage = LocalFileStorage(settings.file_storage_path)
_file_service = FileService(_storage)

# 文件上传白名单（与 conventions.json x-file-type-whitelist 一致）
ALLOWED_EXTENSIONS = {
    ".pdf", ".docx", ".doc", ".xlsx", ".xls", ".pptx", ".ppt",
    ".txt", ".csv", ".md",
    ".png", ".jpg", ".jpeg", ".gif", ".webp",
}


@router.post("/directory")
async def create_directory(
    body: DirectoryCreate,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DirectoryResponse:
    """创建文件夹"""
    d = await _file_service.mkdir(db, UUID(body.project_id), body.name, UUID(body.parent_id) if body.parent_id else None)
    return DirectoryResponse(id=str(d.id), name=d.name, path=d.path)


@router.post("/upload")
async def upload(
    project_id: UUID = Query(...),
    directory_id: UUID | None = Query(None),
    file: UploadFile = FastAPIFile(...),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FileUploadResponse:
    """文件上传（分块）"""
    filename = file.filename or "untitled"
    ext = os.path.splitext(filename)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise AppError(
            code="INVALID_FILE_TYPE",
            message=f"不支持的文件类型: {ext}",
            status_code=400,
            detail={"allowed": sorted(ALLOWED_EXTENSIONS)},
        )
    if file.size and file.size > settings.max_upload_size_mb * 1024 * 1024:
        raise AppError(
            code="FILE_TOO_LARGE",
            message=f"文件过大，最大 {settings.max_upload_size_mb}MB",
            status_code=400,
        )

    f = await _file_service.upload(
        db, project_id, directory_id, filename, file.file, file.content_type
    )
    return FileUploadResponse(
        id=str(f.id), name=f.name, path=f.path, size=f.size, mime_type=f.mime_type,
    )


@router.get("/{file_id}/download")
async def download(
    file_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """文件下载"""
    file_record, content = await _file_service.download(db, file_id)
    return Response(
        content=content,
        media_type=file_record.mime_type or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{file_record.name}"'},
    )


@router.get("/tree/{project_id}")
async def tree(
    project_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[FileTreeNode]:
    """目录树"""
    return await _file_service.get_tree(db, project_id)


@router.delete("/{file_id}")
async def delete_file(
    file_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """删除文件"""
    await _file_service.delete_file(db, file_id)
    return MessageResponse(detail="Deleted")
