"""Excel (.xlsx) to text parser using openpyxl."""

from __future__ import annotations


def parse_xlsx(file_path: str) -> str:
    """Extract cell values from all sheets as plain text."""
    try:
        from openpyxl import load_workbook  # type: ignore[import-untyped]
    except ImportError:
        raise ImportError(
            "openpyxl is required for Excel parsing. Install with: pip install openpyxl"
        )

    wb = load_workbook(file_path, read_only=True, data_only=True)
    sheets: list[str] = []

    for sheet_name in wb.sheetnames:
        ws = wb[sheet_name]
        rows: list[str] = []
        for row in ws.iter_rows(values_only=True):
            cells = [str(c) if c is not None else "" for c in row]
            line = " | ".join(cells).strip()
            if line and line != "|".join([""] * len(cells)):
                rows.append(line)
        if rows:
            sheets.append(f"=== 工作表: {sheet_name} ===\n" + "\n".join(rows))

    wb.close()
    return "\n\n".join(sheets)
