"""File and directory management service."""

import hashlib
import uuid as uuid_mod
from typing import BinaryIO
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.errors import NotFoundError
from apps.server.models.file import Directory, File
from apps.server.schemas.file import FileTreeNode
from apps.server.storage.base import FileStorage


class FileService:
    def __init__(self, storage: FileStorage) -> None:
        self._storage = storage

    async def mkdir(
        self,
        db: AsyncSession,
        project_id: UUID,
        name: str,
        parent_id: UUID | None = None,
    ) -> Directory:
        parent_path = ""
        if parent_id:
            result = await db.execute(
                select(Directory).where(Directory.id == parent_id)
            )
            parent = result.scalar_one_or_none()
            if not parent:
                raise NotFoundError("Parent directory not found")
            parent_path = parent.path

        path = f"{parent_path}/{name}".lstrip("/")
        directory = Directory(
            project_id=project_id,
            parent_id=parent_id,
            name=name,
            path=path,
        )
        db.add(directory)
        await db.flush()
        return directory

    async def upload(
        self,
        db: AsyncSession,
        project_id: UUID,
        directory_id: UUID | None,
        filename: str,
        data: BinaryIO,
        mime_type: str | None = None,
    ) -> File:
        content = data.read()
        checksum = hashlib.sha256(content).hexdigest()
        size = len(content)
        data.seek(0)

        storage_key = f"{project_id}/{uuid_mod.uuid4().hex}/{filename}"
        await self._storage.save(storage_key, data)

        # Build path
        dir_path = ""
        if directory_id:
            result = await db.execute(
                select(Directory).where(Directory.id == directory_id)
            )
            d = result.scalar_one_or_none()
            if d:
                dir_path = d.path

        file_path = f"{dir_path}/{filename}".lstrip("/")

        file_record = File(
            project_id=project_id,
            directory_id=directory_id,
            name=filename,
            path=file_path,
            mime_type=mime_type,
            size=size,
            storage_key=storage_key,
            checksum=checksum,
        )
        db.add(file_record)
        await db.flush()
        return file_record

    async def download(self, db: AsyncSession, file_id: UUID) -> tuple[File, bytes]:
        result = await db.execute(select(File).where(File.id == file_id))
        file_record = result.scalar_one_or_none()
        if not file_record:
            raise NotFoundError("File not found")
        content = await self._storage.load(file_record.storage_key)
        return file_record, content

    async def get_tree(self, db: AsyncSession, project_id: UUID) -> list[FileTreeNode]:
        """Return a flat list of directories and files for a project."""
        dirs_result = await db.execute(
            select(Directory)
            .where(Directory.project_id == project_id)
            .order_by(Directory.path)
        )
        files_result = await db.execute(
            select(File).where(File.project_id == project_id).order_by(File.path)
        )
        tree: list[FileTreeNode] = []
        for d in dirs_result.scalars().all():
            tree.append(
                FileTreeNode(
                    type="directory",
                    id=str(d.id),
                    name=d.name,
                    path=d.path,
                    parent_id=str(d.parent_id) if d.parent_id else None,
                )
            )
        for f in files_result.scalars().all():
            tree.append(
                FileTreeNode(
                    type="file",
                    id=str(f.id),
                    name=f.name,
                    path=f.path,
                    parent_id=str(f.directory_id) if f.directory_id else None,
                    size=f.size,
                    mime_type=f.mime_type,
                )
            )
        return tree

    async def delete_file(self, db: AsyncSession, file_id: UUID) -> None:
        result = await db.execute(select(File).where(File.id == file_id))
        file_record = result.scalar_one_or_none()
        if not file_record:
            raise NotFoundError("File not found")
        await self._storage.delete(file_record.storage_key)
        await db.delete(file_record)
        await db.flush()
