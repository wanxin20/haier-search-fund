"""File management routes: upload, download, tree, directory, delete, share, thumbnail.

路径风格与 03-服务端接口与数据库.md 保持一致。
上传后根据 system_config.knowledge_index.index_on_upload 自动触发知识库索引。
所有涉及 project_id 的接口均校验用户是否为该项目的成员。
"""

from __future__ import annotations

import logging
import os
from urllib.parse import quote
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    Query,
    UploadFile,
    File as FastAPIFile,
)
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.config import settings
from apps.server.db.session import get_db, async_session_factory
from apps.server.middleware.auth import get_current_user
from apps.server.middleware.errors import AppError, NotFoundError
from apps.server.models.user import User
from apps.server.models.file import File, Directory
from apps.server.models.enums import FileVisibility
from apps.server.services.file_service import FileService
from apps.server.storage.local import LocalFileStorage
from apps.server.schemas.file import (
    DirectoryCreate,
    DirectoryResponse,
    FileUploadResponse,
    FileTreeNode,
    FileShareResponse,
)
from apps.server.schemas.common import MessageResponse
from apps.server.dependencies.project_access import (
    check_project_access,
    require_project_access,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/files", tags=["files"])

_storage = LocalFileStorage(settings.file_storage_path)
_file_service = FileService(_storage)

# 文件上传白名单 — 支持文档、图片、视频、音频
ALLOWED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".doc",
    ".xlsx",
    ".xls",
    ".pptx",
    ".ppt",
    ".txt",
    ".csv",
    ".md",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".mp4",
    ".avi",
    ".mov",
    ".webm",
    ".mkv",
    ".mp3",
    ".wav",
    ".flac",
}


@router.post("/directory")
async def create_directory(
    body: DirectoryCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> DirectoryResponse:
    """创建文件夹（需为项目成员）。"""
    await check_project_access(db, UUID(body.project_id), current_user)
    d = await _file_service.mkdir(
        db,
        UUID(body.project_id),
        body.name,
        UUID(body.parent_id) if body.parent_id else None,
    )
    return DirectoryResponse(id=str(d.id), name=d.name, path=d.path)


@router.post("/upload")
async def upload(
    project_id: UUID = Query(...),
    directory_id: UUID | None = Query(None),
    visibility: str = Query(
        FileVisibility.PROJECT, description="文件可见性: personal 或 project"
    ),
    file: UploadFile = FastAPIFile(...),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FileUploadResponse:
    """文件上传（需为项目成员）。上传后自动触发知识库索引。"""
    await check_project_access(db, project_id, user)

    # 校验 visibility 值
    if visibility not in (FileVisibility.PERSONAL, FileVisibility.PROJECT):
        raise AppError(
            code="INVALID_VISIBILITY",
            message="visibility 必须为 personal 或 project",
            status_code=400,
        )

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
        db,
        project_id,
        directory_id,
        filename,
        file.file,
        file.content_type,
        owner_id=user.id,
        visibility=visibility,
    )

    # 先提交文件记录，确保后续操作（索引、返回）都基于已落库的数据
    await db.commit()

    index_on_upload = await _should_index_on_upload(db)
    if index_on_upload:
        background_tasks.add_task(
            _auto_index_file,
            str(f.id),
            str(project_id),
            str(user.id),
        )

    logger.info(
        "文件上传: file=%s, size=%s, visibility=%s, project_id=%s, by user=%s",
        filename,
        f.size,
        visibility,
        project_id,
        user.username,
    )
    return FileUploadResponse(
        id=str(f.id),
        name=f.name,
        path=f.path,
        size=f.size,
        mime_type=f.mime_type,
        visibility=f.visibility,
        owner_id=str(f.owner_id) if f.owner_id else None,
    )


@router.get("/{file_id}/download")
async def download(
    file_id: UUID,
    # TODO: 生产环境需恢复权限校验，当前去除以便 agent WebFetch 直接通过 file_id 访问
    # current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    """文件下载（通过 file_id 直接访问，无需认证）。"""
    file_record, content = await _file_service.download(db, file_id)
    # RFC 5987: 中文文件名需要 UTF-8 编码，latin-1 无法表示非 ASCII 字符
    encoded_name = quote(file_record.name)
    disposition = f"attachment; filename*=UTF-8''{encoded_name}"
    return Response(
        content=content,
        media_type=file_record.mime_type or "application/octet-stream",
        headers={"Content-Disposition": disposition},
    )


@router.get("/thumbnail/{path:path}")
async def get_thumbnail(
    path: str,
    _user: User = Depends(get_current_user),
) -> Response:
    """缩略图访问（知识库图片/视频帧预览）。仅需认证，不校验项目（缩略图无敏感数据）。"""
    try:
        content = await _storage.load(path)
    except FileNotFoundError:
        raise NotFoundError("缩略图不存在")
    return Response(
        content=content,
        media_type="image/jpeg",
        headers={"Cache-Control": "public, max-age=86400"},
    )


@router.get("/tree/{project_id}")
async def tree(
    project_id: UUID,
    current_user: User = Depends(require_project_access()),
    db: AsyncSession = Depends(get_db),
) -> list[FileTreeNode]:
    """目录树（需为项目成员）。按可见性过滤：项目文件 + 当前用户的个人文件。"""
    return await _file_service.get_tree(db, project_id, current_user)


@router.post("/{file_id}/share")
async def share_to_project(
    file_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> FileShareResponse:
    """将个人文件共享到项目（复制一份记录到项目文件，共用物理文件）。

    规则：
    - 仅 visibility=personal 的文件可共享
    - 仅文件所有者可操作
    - 不可重复共享（shared_file_id 非空时拒绝）
    - 共享后个人目录仍可见，项目目录也可见
    """
    # 先校验项目访问权限
    file_result = await db.execute(select(File).where(File.id == file_id))
    file_obj = file_result.scalar_one_or_none()
    if not file_obj:
        raise NotFoundError("文件不存在")
    await check_project_access(db, file_obj.project_id, current_user)

    shared = await _file_service.share_to_project(db, file_id, current_user)

    # 共享后自动触发知识库索引
    index_on_upload = await _should_index_on_upload(db)
    if index_on_upload:
        await db.commit()
        import asyncio

        asyncio.get_event_loop().create_task(
            _auto_index_file(
                str(shared.id), str(shared.project_id), str(current_user.id)
            )
        )

    logger.info(
        "文件共享到项目: file_id=%s → shared_id=%s, by user=%s",
        file_id,
        shared.id,
        current_user.username,
    )
    return FileShareResponse(
        id=str(shared.id),
        name=shared.name,
        path=shared.path,
        size=shared.size,
        mime_type=shared.mime_type,
        visibility=shared.visibility,
        shared_from_id=str(shared.shared_from_id),
    )


@router.delete("/{item_id}")
async def delete_item(
    item_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """删除文件或目录（需为项目成员；目录级联删除子目录和文件）。

    文件删除权限：
    - 个人文件：仅所有者或管理员
    - 项目文件：项目组长或管理员
    """
    # 先查文件表
    file_result = await db.execute(select(File).where(File.id == item_id))
    file_obj = file_result.scalar_one_or_none()
    if file_obj:
        await check_project_access(db, file_obj.project_id, current_user)
        await _file_service.delete_file(db, item_id, current_user)
        logger.info(
            "删除文件: id=%s, name=%s, by user=%s",
            item_id,
            file_obj.name,
            current_user.username,
        )
        return MessageResponse(detail="已删除")

    # 再查目录表
    dir_result = await db.execute(select(Directory).where(Directory.id == item_id))
    dir_obj = dir_result.scalar_one_or_none()
    if dir_obj:
        await check_project_access(db, dir_obj.project_id, current_user)
        # 级联删除目录下的文件存储
        for f in dir_obj.files:
            await _storage.delete(f.storage_key)
        await db.delete(dir_obj)
        await db.flush()
        logger.info(
            "删除目录: id=%s, name=%s, by user=%s",
            item_id,
            dir_obj.name,
            current_user.username,
        )
        return MessageResponse(detail="已删除")

    raise NotFoundError("文件或目录不存在")


# ── 内部辅助 ──────────────────────────────────────────────────


async def _should_index_on_upload(db: AsyncSession) -> bool:
    """复用 knowledge_service 的缓存配置读取。"""
    from apps.server.services.knowledge_service import load_index_config

    cfg = await load_index_config(db)
    return cfg.get("index_on_upload", True)


async def _auto_index_file(file_id: str, project_id: str, user_id: str) -> None:
    """后台任务：自动索引文件到知识库。使用独立 DB session。"""
    from apps.server.services.knowledge_service import KnowledgeService

    try:
        async with async_session_factory() as db:
            await KnowledgeService.index_file(
                db,
                UUID(file_id),
                UUID(project_id),
                UUID(user_id),
            )
    except Exception as exc:
        logger.error("自动索引失败 file_id=%s: %s", file_id, exc)
