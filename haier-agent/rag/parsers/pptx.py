"""PowerPoint (.pptx) to text parser using python-pptx."""

from __future__ import annotations


def parse_pptx(file_path: str) -> str:
    """Extract all text frames from a .pptx presentation."""
    try:
        from pptx import Presentation  # type: ignore[import-untyped]
    except ImportError:
        raise ImportError(
            "python-pptx is required for PPT parsing. Install with: pip install python-pptx"
        )

    prs = Presentation(file_path)
    slides: list[str] = []

    for slide_num, slide in enumerate(prs.slides, 1):
        texts: list[str] = []
        for shape in slide.shapes:
            if shape.has_text_frame:
                for paragraph in shape.text_frame.paragraphs:
                    text = paragraph.text.strip()
                    if text:
                        texts.append(text)
            if shape.has_table:
                table = shape.table
                for row in table.rows:
                    cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                    if cells:
                        texts.append(" | ".join(cells))
        if texts:
            slides.append(f"--- 幻灯片 {slide_num} ---\n" + "\n".join(texts))

    return "\n\n".join(slides)
