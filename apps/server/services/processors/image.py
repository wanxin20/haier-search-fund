"""图片处理器: PNG, JPG, JPEG, GIF, WEBP。

qwen3-vl-embedding 原生支持图片输入，无需先转文字描述。
图片通过 Base64 Data URI 直接传给 DashScope 生成向量。
"""

from __future__ import annotations

import base64
import io
import logging

from apps.server.models.enums import ContentType
from .base import ProcessedChunk

logger = logging.getLogger(__name__)

# 支持的图片 MIME 集合
IMAGE_MIMES = {
    "image/png",
    "image/jpeg",
    "image/gif",
    "image/webp",
    "image/bmp",
    "image/tiff",
}


def _make_thumbnail(content: bytes, max_width: int = 300) -> bytes:
    """生成 JPEG 缩略图用于前端预览。"""
    try:
        from PIL import Image
        img = Image.open(io.BytesIO(content))
        ratio = max_width / img.width
        if ratio < 1:
            new_size = (max_width, int(img.height * ratio))
            img = img.resize(new_size, Image.LANCZOS)
        buf = io.BytesIO()
        img.convert("RGB").save(buf, format="JPEG", quality=75)
        return buf.getvalue()
    except ImportError:
        logger.warning("Pillow 未安装，无法生成缩略图，返回原图")
        return content
    except Exception as exc:
        logger.warning("缩略图生成失败: %s", exc)
        return content


def process_image_file(
    content: bytes,
    mime_type: str,
    filename: str = "",
) -> list[ProcessedChunk]:
    """图片 → ProcessedChunk 列表。

    处理策略：
    1. 生成 Base64 Data URI 供 DashScope 图片 embedding
    2. chunk_text 存储文件名信息（用于全文检索兜底）
    3. 生成缩略图用于前端展示
    """
    # 归一化非标准 MIME 类型
    normalized_mime: str = "image/jpeg" if mime_type in ("image/jpg",) else mime_type
    b64: str = base64.b64encode(content).decode()
    data_uri: str = f"data:{normalized_mime};base64,{b64}"

    thumbnail: bytes = _make_thumbnail(content)
    chunk_text: str = f"[图片] {filename}" if filename else "[图片]"

    return [
        ProcessedChunk(
            content_type=ContentType.IMAGE,
            chunk_text=chunk_text,
            chunk_index=0,
            thumbnail=thumbnail,
            thumbnail_mime="image/jpeg",
            needs_text_embedding=False,  # 用图片 embedding，不走文本
            image_data_uri=data_uri,
            metadata={
                "source": filename,
                "original_mime": mime_type,
                "original_size": len(content),
            },
        )
    ]
