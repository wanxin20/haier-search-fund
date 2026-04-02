"""Local filesystem storage backend with path-traversal protection."""

import shutil
from pathlib import Path
from typing import BinaryIO

import aiofiles

from .base import FileStorage


class LocalFileStorage(FileStorage):
    """Stores files on the local filesystem under a configurable root directory."""

    def __init__(self, root_path: str) -> None:
        self._root = Path(root_path).resolve()
        self._root.mkdir(parents=True, exist_ok=True)

    def _safe_path(self, key: str) -> Path:
        """Resolve key to an absolute path, preventing traversal outside root."""
        target = (self._root / key).resolve()
        if not str(target).startswith(str(self._root)):
            raise ValueError("Path traversal detected")
        return target

    async def save(self, key: str, data: BinaryIO) -> str:
        path = self._safe_path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        content = data.read()
        async with aiofiles.open(path, "wb") as f:
            await f.write(content)
        return key

    async def load(self, key: str) -> bytes:
        path = self._safe_path(key)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {key}")
        async with aiofiles.open(path, "rb") as f:
            return await f.read()

    async def delete(self, key: str) -> None:
        path = self._safe_path(key)
        if path.exists():
            path.unlink()

    async def delete_prefix(self, prefix: str) -> None:
        """删除指定前缀对应的目录及其所有内容。"""
        path = self._safe_path(prefix)
        if path.is_dir():
            shutil.rmtree(path)

    async def exists(self, key: str) -> bool:
        return self._safe_path(key).exists()

    async def get_url(self, key: str, expires: int = 3600) -> str:
        """For local storage, return a relative file path (no pre-signed URLs)."""
        return f"/files/{key}"
