#!/usr/bin/env python3
"""财报解析脚本 — 支持 Excel/PDF/图片多格式财务三表识别与结构化提取。"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path
from typing import Any

from common import parse_number, write_json_output

logger = logging.getLogger(__name__)

# ── 三表科目关键字（用于自动区分报表类型） ──────────────────────

BALANCE_SHEET_KEYWORDS = [
    "资产总计", "负债合计", "所有者权益", "货币资金", "应收账款",
    "流动资产", "非流动资产", "流动负债", "实收资本",
]
INCOME_STATEMENT_KEYWORDS = [
    "营业收入", "营业成本", "营业利润", "利润总额", "净利润",
    "销售费用", "管理费用", "财务费用", "所得税",
]
CASHFLOW_KEYWORDS = [
    "经营活动", "投资活动", "筹资活动", "现金流量",
    "现金及现金等价物", "销售商品",
]

# 格式 → 解析函数映射（模块级常量，避免每次调用重建）
_SUFFIX_FORMAT_MAP: dict[str, str] = {
    ".xlsx": "excel", ".xls": "excel",
    ".pdf": "pdf",
    ".jpg": "image", ".jpeg": "image", ".png": "image", ".bmp": "image",
}


def _extract_fields_from_rows(
    rows: list[list[Any]],
) -> dict[str, float]:
    """从行数据中提取科目-数值对（取每行最后一个有效数值）。"""
    extracted: dict[str, float] = {}
    for row in rows:
        if len(row) < 2:
            continue
        field_name = str(row[0]).strip() if row[0] is not None else ""
        if not field_name:
            continue
        for val in reversed(row[1:]):
            num = parse_number(val)
            if num is not None:
                extracted[field_name] = num
                break
    return extracted


def detect_statement_type(text: str) -> str:
    """根据文本内容中的关键字判断报表类型。"""
    scores = {
        "balance_sheet": sum(1 for kw in BALANCE_SHEET_KEYWORDS if kw in text),
        "income_statement": sum(1 for kw in INCOME_STATEMENT_KEYWORDS if kw in text),
        "cashflow_statement": sum(1 for kw in CASHFLOW_KEYWORDS if kw in text),
    }
    best = max(scores, key=scores.get)  # type: ignore[arg-type]
    if scores[best] == 0:
        return "unknown"
    return best


def parse_excel(file_path: str) -> list[dict[str, Any]]:
    """解析 Excel 格式财报，返回结构化三表数据。"""
    try:
        import pandas as pd
    except ImportError:
        logger.error("需要安装 pandas 和 openpyxl: pip install pandas openpyxl")
        return [{"error": "缺少依赖: pandas, openpyxl"}]

    results: list[dict[str, Any]] = []
    xls = pd.ExcelFile(file_path)

    for sheet_name in xls.sheet_names:
        df = pd.read_excel(xls, sheet_name=sheet_name, header=None)
        # 仅采样前 10 行 + 列头用于报表类型检测，避免大表全量展开
        sample_rows = min(10, len(df))
        sample_text = " ".join(
            str(v) for v in df.iloc[:sample_rows].values.flatten() if pd.notna(v)
        )
        stmt_type = detect_statement_type(sample_text)

        rows = [
            [v for v in row if pd.notna(v)]
            for _, row in df.iterrows()
        ]
        extracted_fields = _extract_fields_from_rows(rows)

        results.append({
            "sheet_name": sheet_name,
            "statement_type": stmt_type,
            "fields": extracted_fields,
        })

    return results


def parse_pdf(file_path: str) -> list[dict[str, Any]]:
    """解析 PDF 格式财报（可编辑 PDF），返回结构化三表数据。"""
    try:
        import pdfplumber
    except ImportError:
        logger.error("需要安装 pdfplumber: pip install pdfplumber")
        return [{"error": "缺少依赖: pdfplumber"}]

    results: list[dict[str, Any]] = []

    with pdfplumber.open(file_path) as pdf:
        all_tables: list[list[list[str | None]]] = []
        text_parts: list[str] = []

        for page in pdf.pages:
            tables = page.extract_tables()
            if tables:
                all_tables.extend(tables)
            else:
                # 仅在无表格时提取文本（延迟提取，避免浪费）
                text_parts.append(page.extract_text() or "")

        if all_tables:
            for i, table in enumerate(all_tables):
                table_text = " ".join(
                    str(cell) for row in table for cell in row if cell
                )
                stmt_type = detect_statement_type(table_text)
                extracted_fields = _extract_fields_from_rows(table)

                results.append({
                    "table_index": i,
                    "statement_type": stmt_type,
                    "fields": extracted_fields,
                })
        else:
            full_text = "\n".join(text_parts)
            stmt_type = detect_statement_type(full_text)
            results.append({
                "statement_type": stmt_type,
                "raw_text": full_text[:2000],
                "fields": {},
                "note": "未检测到表格结构，返回原始文本供人工处理",
            })

    return results


def parse_image(file_path: str) -> list[dict[str, Any]]:
    """解析图片格式财报（需 OCR 能力）。

    实际 OCR 调用依赖外部服务（如阿里云 OCR），此处提供框架代码。
    """
    return [{
        "statement_type": "pending_ocr",
        "source_file": file_path,
        "fields": {},
        "note": "图片格式需通过 OCR 服务识别，请配置 OCR 接口后重试",
    }]


_PARSERS: dict[str, Any] = {
    "excel": parse_excel,
    "pdf": parse_pdf,
    "image": parse_image,
}


def parse_report(file_path: str, file_format: str) -> dict[str, Any]:
    """统一入口：根据文件格式调用对应解析器。"""
    path = Path(file_path)

    if file_format == "auto":
        file_format = _SUFFIX_FORMAT_MAP.get(path.suffix.lower(), "")
        if not file_format:
            return {"error": f"无法自动识别文件格式: {path.suffix}"}

    parser_fn = _PARSERS.get(file_format)
    if not parser_fn:
        return {"error": f"不支持的格式: {file_format}，支持: excel/pdf/image"}

    statements = parser_fn(file_path)

    return {
        "source_file": str(path.name),
        "file_format": file_format,
        "statements": statements,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="财报智能识别与结构化提取")
    sub = parser.add_subparsers(dest="command")

    p_parse = sub.add_parser("parse", help="解析财报文件")
    p_parse.add_argument("--file", required=True, help="财报文件路径")
    p_parse.add_argument(
        "--format",
        default="auto",
        choices=["auto", "excel", "pdf", "image"],
        help="文件格式（默认自动检测）",
    )
    p_parse.add_argument("--output", default=None, help="输出 JSON 文件路径")

    args = parser.parse_args()

    if args.command == "parse":
        result = parse_report(args.file, args.format)
        write_json_output(result, args.output, "解析结果")
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
