"""PDF to text parser using PyMuPDF (fitz)."""

from __future__ import annotations


def parse_pdf(file_path: str) -> str:
    """Extract all text from a PDF file."""
    try:
        import fitz  # PyMuPDF
    except ImportError:
        raise ImportError(
            "PyMuPDF is required for PDF parsing. Install with: pip install pymupdf"
        )

    doc = fitz.open(file_path)
    pages: list[str] = []
    for page_num in range(len(doc)):
        page = doc.load_page(page_num)
        text = page.get_text("text")
        if text.strip():
            pages.append(f"--- 第 {page_num + 1} 页 ---\n{text.strip()}")
    doc.close()
    return "\n\n".join(pages)
