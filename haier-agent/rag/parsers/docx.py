"""Word (.docx) to text parser using python-docx."""

from __future__ import annotations


def parse_docx(file_path: str) -> str:
    """Extract all paragraph text from a .docx file."""
    try:
        from docx import Document  # type: ignore[import-untyped]
    except ImportError:
        raise ImportError(
            "python-docx is required for Word parsing. Install with: pip install python-docx"
        )

    doc = Document(file_path)
    paragraphs: list[str] = []
    for para in doc.paragraphs:
        text = para.text.strip()
        if text:
            paragraphs.append(text)

    # Also extract text from tables
    for table in doc.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                paragraphs.append(" | ".join(cells))

    return "\n\n".join(paragraphs)
