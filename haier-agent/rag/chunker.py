"""Text chunking strategies for RAG indexing."""

from __future__ import annotations

import re
from typing import Sequence


def chunk_text(
    text: str,
    chunk_size: int = 512,
    chunk_overlap: int = 64,
    separators: Sequence[str] = ("\n\n", "\n", "。", ". ", " "),
) -> list[str]:
    """Split *text* into overlapping chunks using recursive separator splitting.

    Tries each separator in order; when a split produces pieces that fit within
    *chunk_size* characters they are accepted.  Overlap is added from the
    trailing portion of the previous chunk.
    """
    if len(text) <= chunk_size:
        return [text.strip()] if text.strip() else []

    # Try each separator
    for sep in separators:
        parts = text.split(sep)
        if len(parts) <= 1:
            continue

        chunks: list[str] = []
        current = ""
        for part in parts:
            candidate = (current + sep + part) if current else part
            if len(candidate) <= chunk_size:
                current = candidate
            else:
                if current:
                    chunks.append(current.strip())
                current = part
        if current:
            chunks.append(current.strip())

        if chunks:
            # Apply overlap
            return _add_overlap(chunks, chunk_overlap)

    # Fallback: hard character split
    chunks = []
    for i in range(0, len(text), chunk_size - chunk_overlap):
        chunk = text[i : i + chunk_size]
        if chunk.strip():
            chunks.append(chunk.strip())
    return chunks


def _add_overlap(chunks: list[str], overlap: int) -> list[str]:
    """Prepend the tail of the previous chunk to each subsequent chunk."""
    if overlap <= 0 or len(chunks) <= 1:
        return chunks
    result = [chunks[0]]
    for i in range(1, len(chunks)):
        prev_tail = chunks[i - 1][-overlap:]
        result.append(prev_tail + chunks[i])
    return result
