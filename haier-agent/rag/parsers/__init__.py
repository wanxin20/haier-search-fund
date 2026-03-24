"""File parser registry — dispatch to the correct parser by extension."""

from __future__ import annotations

from pathlib import Path

from .pdf import parse_pdf
from .docx import parse_docx
from .xlsx import parse_xlsx
from .pptx import parse_pptx
from .base import parse_text

_PARSERS: dict[str, callable] = {
    ".pdf": parse_pdf,
    ".docx": parse_docx,
    ".xlsx": parse_xlsx,
    ".pptx": parse_pptx,
    ".txt": parse_text,
    ".md": parse_text,
    ".csv": parse_text,
}


def parse_file(file_path: str) -> str:
    """Parse the file at *file_path* and return its text content."""
    ext = Path(file_path).suffix.lower()
    parser = _PARSERS.get(ext, parse_text)
    return parser(file_path)
