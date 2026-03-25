"""Base / plain-text parser."""

from __future__ import annotations


def parse_text(file_path: str, encoding: str = "utf-8") -> str:
    """Read a plain text file and return its contents."""
    try:
        with open(file_path, "r", encoding=encoding) as f:
            return f.read()
    except UnicodeDecodeError:
        # Retry with a more forgiving encoding
        with open(file_path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
