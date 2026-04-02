"""Abstract base class for file storage backends."""

from abc import ABC, abstractmethod
from typing import BinaryIO


class FileStorage(ABC):
    @abstractmethod
    async def save(self, key: str, data: BinaryIO) -> str:
        """Save file data under the given key. Returns the storage key."""
        ...

    @abstractmethod
    async def load(self, key: str) -> bytes:
        """Load and return file contents for the given key."""
        ...

    @abstractmethod
    async def delete(self, key: str) -> None:
        """Delete the file at the given key."""
        ...

    @abstractmethod
    async def exists(self, key: str) -> bool:
        """Check whether a file exists at the given key."""
        ...

    async def delete_prefix(self, prefix: str) -> None:
        """删除指定前缀下的所有文件（用于清理缩略图等目录结构）。"""
        ...

    @abstractmethod
    async def get_url(self, key: str, expires: int = 3600) -> str:
        """Return a (possibly pre-signed) URL for the file."""
        ...
