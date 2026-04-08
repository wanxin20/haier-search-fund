"""File and directory management service."""

import hashlib
import uuid as uuid_mod
from typing import BinaryIO
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.middleware.errors import ConflictError, ForbiddenError, NotFoundError
from apps.server.models.file import Directory, File
from apps.server.models.enums import FileVisibility
from apps.server.models.user import User
from apps.server.schemas.file import FileTreeNode
from apps.server.storage.base import FileStorage
from apps.server.dependencies.project_access import _is_admin, _is_project_owner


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
        owner_id: UUID | None = None,
        visibility: str = FileVisibility.PROJECT,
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
            owner_id=owner_id,
            visibility=visibility,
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

    async def get_tree(
        self,
        db: AsyncSession,
        project_id: UUID,
        current_user: User | None = None,
    ) -> list[FileTreeNode]:
        """返回项目的目录树（文件 + 目录），按可见性过滤。

        返回规则：
        - visibility=project 的文件（所有项目成员可见）
        - visibility=personal 且 owner_id=当前用户 的文件（仅自己可见）
        """
        dirs_result = await db.execute(
            select(Directory)
            .where(Directory.project_id == project_id)
            .order_by(Directory.path)
        )

        # 文件查询：项目文件 + 当前用户的个人文件
        file_q = select(File).where(File.project_id == project_id)
        if current_user and not _is_admin(current_user):
            from sqlalchemy import or_
            file_q = file_q.where(
                or_(
                    File.visibility == FileVisibility.PROJECT,
                    (File.visibility == FileVisibility.PERSONAL) & (File.owner_id == current_user.id),
                )
            )
        files_result = await db.execute(file_q.order_by(File.path))

        dirs = dirs_result.scalars().all()
        files = files_result.scalars().all()

        # 批量查询文件所有者用户名，避免循环内查询
        owner_ids = {f.owner_id for f in files if f.owner_id}
        owner_name_map: dict[UUID, str] = {}
        if owner_ids:
            from apps.server.models.user import User
            users_result = await db.execute(
                select(User.id, User.display_name, User.username)
                .where(User.id.in_(owner_ids))
            )
            for uid, display_name, username in users_result.all():
                owner_name_map[uid] = username

        tree: list[FileTreeNode] = []
        for d in dirs:
            tree.append(
                FileTreeNode(
                    type="directory",
                    id=str(d.id),
                    name=d.name,
                    path=d.path,
                    parent_id=str(d.parent_id) if d.parent_id else None,
                )
            )
        for f in files:
            tree.append(
                FileTreeNode(
                    type="file",
                    id=str(f.id),
                    name=f.name,
                    path=f.path,
                    parent_id=str(f.directory_id) if f.directory_id else None,
                    size=f.size,
                    mime_type=f.mime_type,
                    visibility=f.visibility,
                    owner_id=str(f.owner_id) if f.owner_id else None,
                    owner_name=owner_name_map.get(f.owner_id) if f.owner_id else None,
                    shared_file_id=str(f.shared_file_id) if f.shared_file_id else None,
                    shared_from_id=str(f.shared_from_id) if f.shared_from_id else None,
                )
            )
        return tree

    async def share_to_project(
        self,
        db: AsyncSession,
        file_id: UUID,
        current_user: User,
    ) -> File:
        """将个人文件共享到项目（复制一份记录，共用物理文件）。

        规则：
        1. 原文件必须是 personal 且 owner_id=当前用户
        2. shared_file_id 非空则已共享，禁止重复
        3. 创建新 File 记录 B（visibility=project, shared_from_id=A.id）
        4. 回写 A.shared_file_id = B.id
        """
        result = await db.execute(select(File).where(File.id == file_id))
        original = result.scalar_one_or_none()
        if not original:
            raise NotFoundError("文件不存在")

        if original.visibility != FileVisibility.PERSONAL:
            raise ForbiddenError(code="NOT_PERSONAL_FILE", message="仅个人文件可共享到项目")

        if original.owner_id != current_user.id and not _is_admin(current_user):
            raise ForbiddenError(code="NOT_FILE_OWNER", message="仅文件所有者可执行共享操作")

        if original.shared_file_id is not None:
            raise ConflictError("该文件已共享到项目，不可重复共享")

        # 创建项目文件副本 B
        shared_file = File(
            project_id=original.project_id,
            directory_id=original.directory_id,
            name=original.name,
            path=original.path,
            mime_type=original.mime_type,
            size=original.size,
            storage_key=original.storage_key,  # 共用物理文件
            checksum=original.checksum,
            version=original.version,
            metadata_=original.metadata_,
            owner_id=current_user.id,  # 记录谁共享的
            visibility=FileVisibility.PROJECT,
            shared_from_id=original.id,  # 溯源
        )
        db.add(shared_file)
        await db.flush()

        # 回写原文件的共享标记
        original.shared_file_id = shared_file.id
        await db.flush()

        return shared_file

    async def move_file(
        self,
        db: AsyncSession,
        file_id: UUID,
        target_directory_id: UUID | None,
        current_user: User,
    ) -> File:
        """移动文件到目标目录。

        权限规则：
        - personal 文件：仅 owner 本人可移动
        - project 文件：项目成员均可移动

        校验规则：
        - 目标目录必须存在且属于同一项目
        - 目标目录不能与当前目录相同
        """
        result = await db.execute(select(File).where(File.id == file_id))
        file_record = result.scalar_one_or_none()
        if not file_record:
            raise NotFoundError("文件不存在")

        # 权限校验：个人文件仅所有者可移动
        if file_record.visibility == FileVisibility.PERSONAL:
            if file_record.owner_id != current_user.id and not _is_admin(current_user):
                raise ForbiddenError(
                    code="NOT_FILE_OWNER",
                    message="仅文件所有者可移动个人文件",
                )

        # 不允许移到相同目录
        if file_record.directory_id == target_directory_id:
            raise ConflictError("文件已在该目录下，无需移动")

        # 校验目标目录
        dir_path = ""
        if target_directory_id:
            dir_result = await db.execute(
                select(Directory).where(Directory.id == target_directory_id)
            )
            target_dir = dir_result.scalar_one_or_none()
            if not target_dir:
                raise NotFoundError("目标目录不存在")
            if target_dir.project_id != file_record.project_id:
                raise ForbiddenError(
                    code="CROSS_PROJECT_MOVE",
                    message="不允许跨项目移动文件",
                )
            dir_path = target_dir.path

        # 更新文件目录和路径
        file_record.directory_id = target_directory_id
        file_record.path = f"{dir_path}/{file_record.name}".lstrip("/")
        await db.flush()
        return file_record

    async def delete_file(
        self,
        db: AsyncSession,
        file_id: UUID,
        current_user: User | None = None,
    ) -> None:
        """删除文件，处理共享关联和物理文件引用计数。

        权限规则：
        - personal 文件：仅 owner 本人或管理员可删
        - project 文件：项目组长或管理员可删

        共享关联处理：
        - 删个人文件 A（有 shared_file_id=B）：清空 B 的 shared_from_id
        - 删项目文件 B（有 shared_from_id=A）：清空 A 的 shared_file_id
        物理文件：仅当无其他 File 引用同一 storage_key 时才删除。
        """
        result = await db.execute(select(File).where(File.id == file_id))
        file_record = result.scalar_one_or_none()
        if not file_record:
            raise NotFoundError("文件不存在")

        # 权限校验
        if current_user:
            if file_record.visibility == FileVisibility.PERSONAL:
                if file_record.owner_id != current_user.id and not _is_admin(current_user):
                    raise ForbiddenError(code="NOT_FILE_OWNER", message="仅文件所有者或管理员可删除个人文件")
            else:
                # 项目文件：需要项目组长或管理员权限
                if not _is_admin(current_user) and not await _is_project_owner(db, file_record.project_id, current_user.id):
                    raise ForbiddenError(code="NOT_PROJECT_OWNER", message="仅项目组长或管理员可删除项目文件")

        # 处理共享关联
        if file_record.shared_file_id:
            # 本文件是个人文件 A，已共享为 B → 清空 B 的 shared_from_id
            b_result = await db.execute(select(File).where(File.id == file_record.shared_file_id))
            b_file = b_result.scalar_one_or_none()
            if b_file:
                b_file.shared_from_id = None

        if file_record.shared_from_id:
            # 本文件是项目文件 B，共享自 A → 清空 A 的 shared_file_id
            a_result = await db.execute(select(File).where(File.id == file_record.shared_from_id))
            a_file = a_result.scalar_one_or_none()
            if a_file:
                a_file.shared_file_id = None

        # 清理知识库关联数据：knowledge_embeddings → memories → file_index_status
        await db.execute(
            text("DELETE FROM knowledge_embeddings WHERE file_id = :fid"),
            {"fid": str(file_id)},
        )
        await db.execute(
            text("DELETE FROM memories WHERE project_id = :pid AND key = :key"),
            {"pid": str(file_record.project_id), "key": f"file:{file_id}"},
        )
        await db.execute(
            text("DELETE FROM file_index_status WHERE file_id = :fid"),
            {"fid": str(file_id)},
        )
        # 清理缩略图目录
        await self._storage.delete_prefix(f"thumbnails/{file_id}")

        storage_key = file_record.storage_key
        await db.delete(file_record)
        await db.flush()

        # 检查 storage_key 引用计数，无其他引用则删物理文件
        ref_count_result = await db.execute(
            select(func.count()).select_from(File).where(File.storage_key == storage_key)
        )
        ref_count = ref_count_result.scalar() or 0
        if ref_count == 0:
            await self._storage.delete(storage_key)
