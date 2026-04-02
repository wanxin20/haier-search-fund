"""MinIO (S3-compatible) file storage backend."""

import io
from typing import BinaryIO

from miniopy_async import Minio  # type: ignore[import-untyped]

from .base import FileStorage


class MinIOFileStorage(FileStorage):
    """Stores files in a MinIO / S3-compatible bucket."""

    def __init__(
        self,
        endpoint: str,
        access_key: str,
        secret_key: str,
        bucket: str,
        secure: bool = False,
    ) -> None:
        self._client = Minio(
            endpoint, access_key=access_key, secret_key=secret_key, secure=secure
        )
        self._bucket = bucket

    async def _ensure_bucket(self) -> None:
        if not await self._client.bucket_exists(self._bucket):
            await self._client.make_bucket(self._bucket)

    async def save(self, key: str, data: BinaryIO) -> str:
        await self._ensure_bucket()
        content = data.read()
        await self._client.put_object(
            self._bucket,
            key,
            io.BytesIO(content),
            length=len(content),
        )
        return key

    async def load(self, key: str) -> bytes:
        response = await self._client.get_object(self._bucket, key)
        try:
            return await response.read()
        finally:
            response.close()
            await response.release()

    async def delete(self, key: str) -> None:
        await self._client.remove_object(self._bucket, key)

    async def delete_prefix(self, prefix: str) -> None:
        """删除指定前缀下的所有对象。"""
        objects = await self._client.list_objects(self._bucket, prefix=prefix, recursive=True)
        for obj in objects:
            await self._client.remove_object(self._bucket, obj.object_name)

    async def exists(self, key: str) -> bool:
        try:
            await self._client.stat_object(self._bucket, key)
            return True
        except Exception:
            return False

    async def get_url(self, key: str, expires: int = 3600) -> str:
        from datetime import timedelta

        return await self._client.presigned_get_object(
            self._bucket, key, expires=timedelta(seconds=expires)
        )
