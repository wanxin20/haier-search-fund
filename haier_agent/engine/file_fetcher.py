"""文件下载与内容提取 — 从云端 VFS 下载文件并解析为纯文本/图片。

Agent 构建 prompt 前调用，将用户引用的附件预解析，
复用 haier_agent/parsers/ 已有的解析器。

支持会话级 LRU 缓存（按 file_id），避免同一文件在同一会话中重复下载。
"""

from __future__ import annotations

import asyncio
import base64
import logging
import os
import tempfile
import threading
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import PurePosixPath

import httpx

from ..parsers import parse_file

logger = logging.getLogger(__name__)

# 单文件提取后文本最大字符数
_MAX_TEXT_LENGTH = 100_000
# 单文件下载最大字节数（50MB）
_MAX_DOWNLOAD_BYTES = 50 * 1024 * 1024
# 图片发给 API 的 base64 大小上限（5MB raw ≈ 3.75MB 留余量）
_MAX_IMAGE_RAW_BYTES = 3_750_000

# 支持的图片扩展名及 MIME 映射（不依赖系统 mimetypes，确保 .webp 等覆盖）
_IMAGE_MIME: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
}


# ── 解析结果 ──────────────────────────────────────────────────────


@dataclass
class ParseResult:
    """文件解析结果。"""
    ok: bool
    content: str           # 成功时为文本内容，失败时为错误说明
    content_type: str = "text"  # "text" | "image"
    media_type: str = ""   # 图片时为 MIME，如 "image/png"
    truncated: bool = False  # 文本是否被截断


# ── 会话级 LRU 缓存 ──────────────────────────────────────────────


class FileCache:
    """按 file_id 缓存解析结果的 LRU 缓存。线程安全。

    VFS 文件 file_id 是 UUID，内容不变，无需 mtime 检测。
    """

    def __init__(self, max_entries: int = 100, max_size_bytes: int = 25 * 1024 * 1024):
        self._max_entries = max_entries
        self._max_size_bytes = max_size_bytes
        self._cache: OrderedDict[str, ParseResult] = OrderedDict()
        self._current_size = 0
        self._lock = threading.Lock()
        self._hits = 0
        self._misses = 0

    def get(self, file_id: str) -> ParseResult | None:
        with self._lock:
            if file_id in self._cache:
                self._cache.move_to_end(file_id)
                self._hits += 1
                return self._cache[file_id]
            self._misses += 1
            return None

    def put(self, file_id: str, result: ParseResult) -> None:
        with self._lock:
            # 已存在则先移除旧条目的大小
            if file_id in self._cache:
                self._current_size -= len(self._cache[file_id].content)
                del self._cache[file_id]

            entry_size = len(result.content)
            # 驱逐 LRU 直到满足限制
            while self._cache and (
                len(self._cache) >= self._max_entries
                or self._current_size + entry_size > self._max_size_bytes
            ):
                _, evicted = self._cache.popitem(last=False)
                self._current_size -= len(evicted.content)

            self._cache[file_id] = result
            self._current_size += entry_size

    @property
    def stats(self) -> dict[str, int]:
        return {"hits": self._hits, "misses": self._misses, "size": len(self._cache)}


# 全局缓存实例（跨请求复用，同一 Agent 进程内共享）
_global_cache = FileCache()


def get_file_cache() -> FileCache:
    """获取全局文件缓存实例。"""
    return _global_cache


# ── 核心接口 ──────────────────────────────────────────────────────


async def fetch_and_parse(
    client: httpx.AsyncClient,
    server_url: str,
    file_id: str,
    filename: str,
) -> ParseResult:
    """从云端下载文件并提取内容（文本或图片 base64）。

    [云端已禁用] 直接返回失败结果，不再访问 apps/server 的 VFS。
    原实现：优先查缓存，未命中则从云端下载并按类型（图片/文档）解析。
    """
    # [云端已禁用] 直接返回失败，跳过缓存查询和下载
    return ParseResult(ok=False, content="云端服务已禁用，无法获取附件")

    # ── 以下为原实现，已整体注释（不可达） ────────────────────────
    # # 查缓存
    # cached = _global_cache.get(file_id)
    # if cached is not None:
    #     logger.info("file_cache_hit", file_id=file_id, name=filename)
    #     return cached
    #
    # ext = PurePosixPath(filename).suffix.lower()
    #
    # # 下载
    # try:
    #     content_bytes = await _download(client, server_url, file_id)
    # except Exception as exc:
    #     logger.warning("文件下载失败: file_id=%s, error=%s", file_id, exc)
    #     return ParseResult(ok=False, content=f"文件下载失败: {exc}")
    #
    # # 根据类型分派：图片 or 文档
    # if ext in _IMAGE_MIME:
    #     result = _process_image(content_bytes, ext)
    # else:
    #     result = await _process_document(content_bytes, ext)
    #
    # # 成功则存缓存
    # if result.ok:
    #     _global_cache.put(file_id, result)
    #
    # return result


# ── 下载 ──────────────────────────────────────────────────────────


async def _download(client: httpx.AsyncClient, server_url: str, file_id: str) -> bytes:
    """流式下载文件，带大小限制。

    [云端已禁用] 直接抛 RuntimeError。
    """
    raise RuntimeError("云端服务已禁用，无法下载文件")

    # ── 原实现 ────────────────────────────────────────────────────
    # url = f"{server_url.rstrip('/')}/api/files/{file_id}/download"
    # async with client.stream("GET", url) as resp:
    #     resp.raise_for_status()
    #     chunks: list[bytes] = []
    #     total = 0
    #     async for chunk in resp.aiter_bytes():
    #         total += len(chunk)
    #         if total > _MAX_DOWNLOAD_BYTES:
    #             raise ValueError(f"文件大小超过限制 ({_MAX_DOWNLOAD_BYTES // 1024 // 1024}MB)")
    #         chunks.append(chunk)
    # return b"".join(chunks)


# ── 文档解析 ──────────────────────────────────────────────────────


async def _process_document(data: bytes, ext: str) -> ParseResult:
    """解析文档类文件为文本。"""
    try:
        text = await asyncio.get_running_loop().run_in_executor(
            None, _parse_via_tempfile, data, ext,
        )
    except Exception as exc:
        logger.warning("文件解析失败: ext=%s, error=%s", ext, exc)
        return ParseResult(ok=False, content=f"文件解析失败: {exc}")

    truncated = False
    if len(text) > _MAX_TEXT_LENGTH:
        text = text[:_MAX_TEXT_LENGTH]
        truncated = True

    return ParseResult(ok=True, content=text, content_type="text", truncated=truncated)


def _parse_via_tempfile(data: bytes, ext: str) -> str:
    """将字节写入临时文件，调用已有的 parsers 模块解析。"""
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(data)
        tmp_path = tmp.name
    try:
        return parse_file(tmp_path)
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass


# ── 图片处理 ──────────────────────────────────────────────────────


def _process_image(data: bytes, ext: str) -> ParseResult:
    """将图片转为 base64，超大图缩放。"""
    media_type = _IMAGE_MIME.get(ext, "image/png")

    if len(data) > _MAX_IMAGE_RAW_BYTES:
        try:
            data = _resize_image(data, _MAX_IMAGE_RAW_BYTES)
            media_type = "image/jpeg"  # _resize_image 统一输出 JPEG
        except Exception as exc:
            logger.warning("图片缩放失败: %s", exc)
            return ParseResult(ok=False, content=f"图片处理失败: {exc}")

    b64 = base64.b64encode(data).decode("ascii")
    return ParseResult(
        ok=True,
        content=b64,
        content_type="image",
        media_type=media_type,
    )


def _resize_image(data: bytes, max_bytes: int) -> bytes:
    """缩放图片到指定大小以内（JPEG 渐进降质）。"""
    from PIL import Image
    import io

    img = Image.open(io.BytesIO(data))
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")

    # 先限制尺寸到 2000x2000
    max_dim = 2000
    if img.width > max_dim or img.height > max_dim:
        img.thumbnail((max_dim, max_dim), Image.LANCZOS)

    # 渐进降低 JPEG 质量
    for quality in (80, 60, 40, 20):
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=quality)
        if buf.tell() <= max_bytes:
            return buf.getvalue()

    # 最后手段：进一步缩小尺寸
    img.thumbnail((1000, 1000), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=20)
    return buf.getvalue()
