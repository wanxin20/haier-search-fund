"""File management routes: upload, download, tree, mkdir, delete."""

from uuid import UUID

from pydantic import BaseModel
from fastapi import APIRouter, Depends, Query, UploadFile, File as FastAPIFile
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.config import settings
from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.models.user import User
from apps.server.services.file_service import FileService
from apps.server.storage.local import LocalFileStorage

router = APIRouter(prefix="/api/files", tags=["files"])

# Initialise the file service with the configured storage backend
_storage = LocalFileStorage(settings.file_storage_path)
_file_service = FileService(_storage)


class MkdirRequest(BaseModel):
    project_id: UUID
    name: str
    parent_id: UUID | None = None


@router.post("/mkdir")
async def mkdir(
    body: MkdirRequest,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    d = await _file_service.mkdir(db, body.project_id, body.name, body.parent_id)
    return {"id": str(d.id), "name": d.name, "path": d.path}


@router.post("/upload")
async def upload(
    project_id: UUID = Query(...),
    directory_id: UUID | None = Query(None),
    file: UploadFile = FastAPIFile(...),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    f = await _file_service.upload(
        db, project_id, directory_id, file.filename or "untitled", file.file, file.content_type
    )
    return {
        "id": str(f.id),
        "name": f.name,
        "path": f.path,
        "size": f.size,
        "mime_type": f.mime_type,
    }


@router.get("/download/{file_id}")
async def download(
    file_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    file_record, content = await _file_service.download(db, file_id)
    return Response(
        content=content,
        media_type=file_record.mime_type or "application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="{file_record.name}"'},
    )


@router.get("/tree")
async def tree(
    project_id: UUID = Query(...),
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await _file_service.get_tree(db, project_id)


@router.delete("/{file_id}")
async def delete_file(
    file_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    await _file_service.delete_file(db, file_id)
    return {"detail": "Deleted"}
