"""BP 文件智能解析工具 — 支持 Word(.docx)、PDF、PPT(.pptx)、扫描件多种格式。

使用方式：
    # 单文件解析
    python bp_parser.py parse --file "XX公司BP.pdf" --output parsed_bp.json

    # 批量解析
    python bp_parser.py parse-batch --dir "./bp_files/" --output parsed_batch.json

输入：BP 文件路径（支持 .docx / .pdf / .pptx）
输出 JSON 格式：
{
    "file_name": "XX公司BP.pdf",
    "file_format": "pdf",
    "file_size_mb": 2.5,
    "parsed_at": "2026-03-31T10:00:00Z",
    "sections": [
        {
            "index": 1,
            "title": "公司简介",
            "level": 1,
            "content": "...",
            "tables": [...],
            "images": [...]
        }
    ],
    "tables_count": 5,
    "images_count": 3,
    "total_sections": 12,
    "raw_text": "..."
}
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from pathlib import Path
from typing import Any

from bp_utils import BPFileNotFoundError, save_json, utc_now_iso


# ── 格式检测 ────────────────────────────────────────────────────

SUPPORTED_FORMATS: dict[str, str] = {
    ".docx": "word",
    ".pdf": "pdf",
    ".pptx": "ppt",
}


def detect_format(file_path: str) -> str:
    """检测 BP 文件格式，不支持的格式抛出 ValueError。"""
    ext = Path(file_path).suffix.lower()
    if ext not in SUPPORTED_FORMATS:
        raise ValueError(f"不支持的文件格式: {ext}，支持格式: {', '.join(SUPPORTED_FORMATS.keys())}")
    return SUPPORTED_FORMATS[ext]


def get_file_size_mb(file_path: str) -> float:
    """获取文件大小（MB）。"""
    return round(os.path.getsize(file_path) / (1024 * 1024), 2)


# ── Word 解析 ──────────────────────────────────────────────────

def parse_docx(file_path: str) -> dict[str, Any]:
    """解析 Word(.docx) 格式 BP。"""
    try:
        from docx import Document
    except ImportError:
        print("⚠️ python-docx 未安装，请运行: pip install python-docx")
        sys.exit(1)

    doc = Document(file_path)
    sections: list[dict[str, Any]] = []
    tables: list[dict[str, Any]] = []
    current_section: dict[str, Any] | None = None
    section_index = 0

    # 解析段落，识别标题层级
    for para in doc.paragraphs:
        style_name = para.style.name.lower() if para.style else ""
        text = para.text.strip()
        if not text:
            continue

        # 识别标题
        level = _detect_heading_level(style_name, text)
        if level > 0:
            section_index += 1
            current_section = {
                "index": section_index,
                "title": text,
                "level": level,
                "content": "",
                "tables": [],
                "images": [],
            }
            sections.append(current_section)
        elif current_section is not None:
            current_section["content"] += text + "\n"
        else:
            # 标题前的内容，创建默认章节
            section_index += 1
            current_section = {
                "index": section_index,
                "title": "前言",
                "level": 0,
                "content": text + "\n",
                "tables": [],
                "images": [],
            }
            sections.append(current_section)

    # 解析表格
    for i, table in enumerate(doc.tables):
        table_data = _parse_docx_table(table)
        tables.append({
            "table_index": i + 1,
            "headers": table_data["headers"],
            "rows": table_data["rows"],
            "row_count": len(table_data["rows"]),
        })
        # 将表格关联到最近的章节
        if sections:
            sections[-1]["tables"].append(table_data)

    return {
        "sections": sections,
        "tables": tables,
        "raw_text": "\n".join(p.text for p in doc.paragraphs if p.text.strip()),
    }


def _detect_heading_level(style_name: str, text: str) -> int:
    """检测标题层级。"""
    # Word 样式检测
    if "heading 1" in style_name or "标题 1" in style_name:
        return 1
    if "heading 2" in style_name or "标题 2" in style_name:
        return 2
    if "heading 3" in style_name or "标题 3" in style_name:
        return 3

    # 基于文本格式检测（如"一、""1.""1.1"）
    if re.match(r"^[一二三四五六七八九十]+[、.]", text):
        return 1
    if re.match(r"^[（(][一二三四五六七八九十]+[）)]", text):
        return 2
    # 三级标题必须先于二级检测，否则 "1.2.3" 会被 "1.2" 匹配
    if re.match(r"^\d+\.\d+\.\d+", text):
        return 3
    if re.match(r"^\d+\.\d+", text):
        return 2

    return 0


def _parse_docx_table(table) -> dict[str, Any]:
    """解析 Word 表格为结构化数据。"""
    rows = []
    for row in table.rows:
        cells = [cell.text.strip() for cell in row.cells]
        rows.append(cells)

    headers = rows[0] if rows else []
    data_rows = rows[1:] if len(rows) > 1 else []

    return {
        "headers": headers,
        "rows": data_rows,
    }


# ── PDF 解析 ──────────────────────────────────────────────────

def parse_pdf(file_path: str) -> dict[str, Any]:
    """解析 PDF 格式 BP（可编辑 PDF 和扫描件）。"""
    try:
        import pdfplumber
    except ImportError:
        print("⚠️ pdfplumber 未安装，请运行: pip install pdfplumber")
        sys.exit(1)

    sections: list[dict[str, Any]] = []
    tables: list[dict[str, Any]] = []
    raw_text_parts: list[str] = []
    section_index = 0
    current_section: dict[str, Any] | None = None
    is_scanned = True  # 假设是扫描件，如果能提取文本则改为 False

    with pdfplumber.open(file_path) as pdf:
        for page_num, page in enumerate(pdf.pages, 1):
            text = page.extract_text() or ""

            if text.strip():
                is_scanned = False

            raw_text_parts.append(text)

            # 按行解析，识别标题
            for line in text.split("\n"):
                line = line.strip()
                if not line:
                    continue

                level = _detect_heading_level("", line)
                if level > 0:
                    section_index += 1
                    current_section = {
                        "index": section_index,
                        "title": line,
                        "level": level,
                        "content": "",
                        "tables": [],
                        "images": [],
                        "page": page_num,
                    }
                    sections.append(current_section)
                elif current_section is not None:
                    current_section["content"] += line + "\n"
                else:
                    section_index += 1
                    current_section = {
                        "index": section_index,
                        "title": f"第{page_num}页",
                        "level": 0,
                        "content": line + "\n",
                        "tables": [],
                        "images": [],
                        "page": page_num,
                    }
                    sections.append(current_section)

            # 提取表格
            page_tables = page.extract_tables() or []
            for t_idx, t_data in enumerate(page_tables):
                if t_data and len(t_data) > 0:
                    headers = [str(c) if c else "" for c in t_data[0]]
                    rows = [[str(c) if c else "" for c in row] for row in t_data[1:]]
                    table_info = {
                        "table_index": len(tables) + 1,
                        "headers": headers,
                        "rows": rows,
                        "row_count": len(rows),
                        "page": page_num,
                    }
                    tables.append(table_info)
                    if current_section:
                        current_section["tables"].append({"headers": headers, "rows": rows})

    # 扫描件 PDF 提示 OCR
    if is_scanned:
        print("⚠️ 检测到扫描件 PDF，建议安装 tesseract 进行 OCR 识别")

    raw_text = "\n".join(raw_text_parts)

    return {
        "sections": sections,
        "tables": tables,
        "raw_text": raw_text,
        "is_scanned": is_scanned,
    }


# ── PPT 解析 ──────────────────────────────────────────────────

def parse_pptx(file_path: str) -> dict[str, Any]:
    """解析 PPT(.pptx) 格式 BP。"""
    try:
        from pptx import Presentation
    except ImportError:
        print("⚠️ python-pptx 未安装，请运行: pip install python-pptx")
        sys.exit(1)

    prs = Presentation(file_path)
    sections: list[dict[str, Any]] = []
    tables: list[dict[str, Any]] = []
    raw_text_parts: list[str] = []

    for slide_num, slide in enumerate(prs.slides, 1):
        slide_title = ""
        slide_content = ""

        for shape in slide.shapes:
            # 提取标题
            if shape.has_text_frame:
                text = shape.text_frame.text.strip()
                if shape.shape_type is not None and hasattr(shape, "placeholder_format"):
                    if shape.placeholder_format is not None and shape.placeholder_format.idx == 0:
                        slide_title = text
                    else:
                        slide_content += text + "\n"
                else:
                    slide_content += text + "\n"
                raw_text_parts.append(text)

            # 提取表格
            if shape.has_table:
                table = shape.table
                headers = [cell.text.strip() for cell in table.rows[0].cells]
                rows = []
                for row in list(table.rows)[1:]:
                    rows.append([cell.text.strip() for cell in row.cells])
                tables.append({
                    "table_index": len(tables) + 1,
                    "headers": headers,
                    "rows": rows,
                    "row_count": len(rows),
                    "slide": slide_num,
                })

        sections.append({
            "index": slide_num,
            "title": slide_title or f"幻灯片 {slide_num}",
            "level": 1,
            "content": slide_content,
            "tables": [],
            "images": [],
            "slide": slide_num,
        })

    raw_text = "\n".join(raw_text_parts)

    return {
        "sections": sections,
        "tables": tables,
        "raw_text": raw_text,
    }


# ── 统一解析入口 ──────────────────────────────────────────────

FORMAT_PARSERS: dict[str, Any] = {
    "word": parse_docx,
    "pdf": parse_pdf,
    "ppt": parse_pptx,
}


def parse_bp(file_path: str) -> dict[str, Any]:
    """统一 BP 解析入口，文件不存在时抛出 BPFileNotFoundError。"""
    p = Path(file_path)
    if not p.exists():
        raise BPFileNotFoundError(f"文件不存在: {file_path}")

    file_format = detect_format(file_path)
    parser = FORMAT_PARSERS[file_format]

    print(f"📄 开始解析: {p.name}（格式: {file_format}）")
    result = parser(file_path)

    result["file_name"] = p.name
    result["file_format"] = file_format
    result["file_size_mb"] = get_file_size_mb(file_path)
    result["parsed_at"] = utc_now_iso()

    sections_count = len(result.get("sections", []))
    tables_count = len(result.get("tables", []))
    print(f"✅ 解析完成: {sections_count} 个章节, {tables_count} 个表格")
    return result


# ── CLI 入口 ────────────────────────────────────────────────────

def cmd_parse(args: argparse.Namespace) -> None:
    """单文件解析。"""
    result = parse_bp(args.file)
    save_json(args.output, result)
    print(f"✅ 解析结果已保存: {args.output}")


def cmd_parse_batch(args: argparse.Namespace) -> None:
    """批量解析。"""
    bp_dir = Path(args.dir)
    if not bp_dir.exists():
        print(f"目录不存在: {args.dir}")
        sys.exit(1)

    bp_files = []
    for ext in SUPPORTED_FORMATS:
        bp_files.extend(bp_dir.glob(f"*{ext}"))

    if not bp_files:
        print(f"⚠️ 目录 {args.dir} 下未找到支持格式的 BP 文件")
        sys.exit(1)

    batch_limit = args.limit or 10
    if len(bp_files) > batch_limit:
        print(f"⚠️ 文件数量 {len(bp_files)} 超过批量上限 {batch_limit}，仅处理前 {batch_limit} 个")
        bp_files = bp_files[:batch_limit]

    results = []
    for file_path in bp_files:
        try:
            result = parse_bp(str(file_path))
            results.append(result)
        except Exception as e:
            print(f"❌ 解析失败: {file_path.name} — {e}")
            results.append({
                "file_name": file_path.name,
                "error": str(e),
                "parsed_at": utc_now_iso(),
            })

    success_count = sum(1 for r in results if "error" not in r)
    output = {
        "batch_size": len(results),
        "success_count": success_count,
        "error_count": len(results) - success_count,
        "parsed_at": utc_now_iso(),
        "results": results,
    }
    save_json(args.output, output)
    print(f"✅ 批量解析完成: {output['success_count']}/{output['batch_size']} 成功")


def main() -> None:
    """命令行入口。"""
    parser = argparse.ArgumentParser(description="BP 文件智能解析工具")
    subparsers = parser.add_subparsers(dest="command", help="解析命令")

    # parse
    p_parse = subparsers.add_parser("parse", help="单文件解析")
    p_parse.add_argument("--file", required=True, help="BP 文件路径")
    p_parse.add_argument("--output", required=True, help="输出 JSON 路径")
    p_parse.set_defaults(func=cmd_parse)

    # parse-batch
    p_batch = subparsers.add_parser("parse-batch", help="批量解析")
    p_batch.add_argument("--dir", required=True, help="BP 文件目录")
    p_batch.add_argument("--limit", type=int, default=10, help="批量上限（默认 10）")
    p_batch.add_argument("--output", required=True, help="输出 JSON 路径")
    p_batch.set_defaults(func=cmd_parse_batch)

    args = parser.parse_args()
    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(1)
    args.func(args)


if __name__ == "__main__":
    main()
