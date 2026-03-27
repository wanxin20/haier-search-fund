"""内容处理器基类与统一数据结构。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ProcessedChunk:
    """统一的处理结果块 — 所有处理器输出此结构。

    Attributes:
        content_type: 内容类型 text | image | video_frame | video | audio_transcript
        chunk_text: 文本内容（文本类）或文件描述信息（图片/视频类）
        chunk_index: 块序号
        thumbnail: 缩略图字节（图片/视频帧），用于前端预览
        thumbnail_mime: 缩略图 MIME 类型
        metadata: 额外元信息（页码、时间戳等）
        needs_text_embedding: True 表示通过文本向量化，False 表示通过图片/视频直接向量化
        image_data_uri: 图片 Data URI，用于 DashScope 图片 embedding
    """
    content_type: str
    chunk_text: str
    chunk_index: int
    thumbnail: bytes | None = None
    thumbnail_mime: str = "image/jpeg"
    metadata: dict[str, Any] = field(default_factory=dict)
    needs_text_embedding: bool = True
    image_data_uri: str | None = None
