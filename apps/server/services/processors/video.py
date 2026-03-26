"""视频处理器: MP4, AVI, MOV, WEBM, MKV。

处理策略：
- 优先: 如果视频可公网访问（MinIO/OSS），直接传 URL 给 DashScope 整体向量化
- 回退: 用 OpenCV 抽取关键帧 → 每帧作为图片独立向量化
"""

from __future__ import annotations

import base64
import logging
import os
import tempfile
from typing import Any

from apps.server.models.enums import ContentType
from .base import ProcessedChunk

logger = logging.getLogger(__name__)

# 支持的视频 MIME 集合
VIDEO_MIMES = {
    "video/mp4",
    "video/quicktime",      # .mov
    "video/x-msvideo",      # .avi
    "video/webm",
    "video/x-matroska",     # .mkv
    "video/mpeg",
}


def _extract_frames(
    content: bytes,
    frame_interval: int = 10,
    max_frames: int = 30,
) -> list[tuple[bytes, float]]:
    """用 OpenCV 从视频提取关键帧。

    Returns:
        [(jpeg_bytes, timestamp_seconds), ...]
    """
    try:
        import cv2
        import numpy as np  # noqa: F401
    except ImportError:
        logger.warning("opencv-python-headless 未安装，无法提取视频帧")
        return []

    # 写入临时文件供 OpenCV 读取
    tmp: Any = tempfile.NamedTemporaryFile(suffix=".mp4", delete=False)
    tmp_path: str = tmp.name
    try:
        tmp.write(content)
        tmp.close()

        cap = cv2.VideoCapture(tmp_path)
        if not cap.isOpened():
            logger.warning("OpenCV 无法打开视频文件")
            return []

        fps: float = cap.get(cv2.CAP_PROP_FPS) or 25.0
        total_frames: int = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
        duration: float = total_frames / fps if fps > 0 else 0.0

        frames: list[tuple[bytes, float]] = []
        for sec in range(0, int(duration), frame_interval):
            if len(frames) >= max_frames:
                break
            cap.set(cv2.CAP_PROP_POS_FRAMES, int(sec * fps))
            ret, frame = cap.read()
            if not ret:
                continue

            # 缩放到合理尺寸
            h, w = frame.shape[:2]
            if w > 640:
                scale = 640 / w
                frame = cv2.resize(frame, (640, int(h * scale)))

            _, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 75])
            frames.append((buf.tobytes(), float(sec)))

        cap.release()
        return frames
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


def process_video_file(
    content: bytes,
    mime_type: str,
    filename: str = "",
    frame_interval: int = 10,
    max_frames: int = 30,
) -> list[ProcessedChunk]:
    """视频 → ProcessedChunk 列表。

    回退方案：抽帧后每帧作为图片独立向量化。
    每帧生成一个 ProcessedChunk，通过 image_data_uri 传给 DashScope。
    """
    frames: list[tuple[bytes, float]] = _extract_frames(content, frame_interval, max_frames)

    if not frames:
        # 无法抽帧时，至少记录一条文件信息
        return [
            ProcessedChunk(
                content_type=ContentType.VIDEO,
                chunk_text=f"[视频] {filename}" if filename else "[视频]",
                chunk_index=0,
                needs_text_embedding=True,  # 仅文件名文本向量化
                metadata={"source": filename, "original_mime": mime_type},
            )
        ]

    chunks: list[ProcessedChunk] = []
    for i, (frame_bytes, timestamp_sec) in enumerate(frames):
        b64: str = base64.b64encode(frame_bytes).decode()
        data_uri: str = f"data:image/jpeg;base64,{b64}"

        chunks.append(ProcessedChunk(
            content_type=ContentType.VIDEO_FRAME,
            chunk_text=f"[视频帧 {timestamp_sec:.0f}s] {filename}",
            chunk_index=i,
            thumbnail=frame_bytes,
            thumbnail_mime="image/jpeg",
            needs_text_embedding=False,
            image_data_uri=data_uri,
            metadata={
                "source": filename,
                "timestamp_sec": timestamp_sec,
                "frame_index": i,
                "original_mime": mime_type,
            },
        ))

    return chunks
