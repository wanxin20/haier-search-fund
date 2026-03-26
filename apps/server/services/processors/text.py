"""文本类文件处理器: PDF, DOCX, XLSX, PPTX, TXT, CSV, MD。

解析文件内容 → 递归分块 → 输出 ProcessedChunk 列表。
"""

from __future__ import annotations

import io
import logging
from collections.abc import Callable
from typing import Sequence

from apps.server.models.enums import ContentType
from .base import ProcessedChunk

logger = logging.getLogger(__name__)

# 支持的文本类 MIME 集合
TEXT_MIMES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",  # docx
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",        # xlsx
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",# pptx
    # 注意: 旧格式 .doc/.xls/.ppt 为二进制格式，暂不支持解析
    "text/plain",
    "text/csv",
    "text/markdown",
}


# ── 文件解析器 ─────────────────────────────────────────────────

def _parse_pdf(content: bytes) -> str:
    try:
        import fitz  # PyMuPDF
        doc = fitz.open(stream=content, filetype="pdf")
        texts = [page.get_text() for page in doc]
        doc.close()
        return "\n".join(texts)
    except ImportError:
        logger.warning("PyMuPDF (fitz) 未安装，PDF 文件无法解析")
        return ""


def _parse_docx(content: bytes) -> str:
    try:
        from docx import Document
        doc = Document(io.BytesIO(content))
        return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
    except ImportError:
        logger.warning("python-docx 未安装，DOCX 文件无法解析")
        return ""


def _parse_xlsx(content: bytes) -> str:
    try:
        from openpyxl import load_workbook
        wb = load_workbook(io.BytesIO(content), read_only=True)
        lines: list[str] = []
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True):
                cells = [str(c) if c is not None else "" for c in row]
                line = " | ".join(cells).strip()
                if line and line != "|".join([""] * len(cells)):
                    lines.append(line)
        wb.close()
        return "\n".join(lines)
    except ImportError:
        logger.warning("openpyxl 未安装，XLSX 文件无法解析")
        return ""


def _parse_pptx(content: bytes) -> str:
    try:
        from pptx import Presentation
        prs = Presentation(io.BytesIO(content))
        texts: list[str] = []
        for slide in prs.slides:
            for shape in slide.shapes:
                if shape.has_text_frame:
                    text = shape.text_frame.text.strip()
                    if text:
                        texts.append(text)
        return "\n".join(texts)
    except ImportError:
        logger.warning("python-pptx 未安装，PPTX 文件无法解析")
        return ""


def _parse_text(content: bytes) -> str:
    return content.decode("utf-8", errors="replace")


_PARSERS: dict[str, Callable[[bytes], str]] = {
    "application/pdf": _parse_pdf,
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document": _parse_docx,
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet": _parse_xlsx,
    "application/vnd.openxmlformats-officedocument.presentationml.presentation": _parse_pptx,
    "text/plain": _parse_text,
    "text/csv": _parse_text,
    "text/markdown": _parse_text,
}


# ── 分块 ───────────────────────────────────────────────────────

def chunk_text(
    text: str,
    chunk_size: int = 512,
    chunk_overlap: int = 64,
    separators: Sequence[str] = ("\n\n", "\n", "。", ". ", " "),
) -> list[str]:
    """递归分隔符分块，与客户端 chunker.py 逻辑一致。"""
    if len(text) <= chunk_size:
        return [text.strip()] if text.strip() else []

    for sep in separators:
        parts: list[str] = text.split(sep)
        if len(parts) <= 1:
            continue

        chunks: list[str] = []
        current: str = ""
        for part in parts:
            candidate: str = (current + sep + part) if current else part
            if len(candidate) <= chunk_size:
                current = candidate
            else:
                if current:
                    chunks.append(current.strip())
                current = part
        if current:
            chunks.append(current.strip())

        if chunks:
            return _apply_overlap(chunks, chunk_overlap)

    # 硬分割兜底
    chunks: list[str] = []
    step: int = max(chunk_size - chunk_overlap, 1)
    for i in range(0, len(text), step):
        chunk: str = text[i: i + chunk_size].strip()
        if chunk:
            chunks.append(chunk)
    return chunks


def _apply_overlap(chunks: list[str], overlap: int) -> list[str]:
    """前一块尾部重叠追加到下一块。"""
    if overlap <= 0 or len(chunks) <= 1:
        return chunks
    result: list[str] = [chunks[0]]
    for i in range(1, len(chunks)):
        prev_tail: str = chunks[i - 1][-overlap:]
        result.append(prev_tail + chunks[i])
    return result


# ── 主入口 ─────────────────────────────────────────────────────

def process_text_file(
    content: bytes,
    mime_type: str,
    chunk_size: int = 512,
    chunk_overlap: int = 64,
) -> list[ProcessedChunk]:
    """文本类文件 → ProcessedChunk 列表。"""
    parser: Callable[[bytes], str] = _PARSERS.get(mime_type, _parse_text)
    raw_text: str = parser(content)
    if not raw_text.strip():
        return []

    chunks = chunk_text(raw_text, chunk_size, chunk_overlap)
    return [
        ProcessedChunk(
            content_type=ContentType.TEXT,
            chunk_text=chunk,
            chunk_index=i,
            needs_text_embedding=True,
            metadata={"char_offset": i * max(chunk_size - chunk_overlap, 1)},
        )
        for i, chunk in enumerate(chunks)
    ]
