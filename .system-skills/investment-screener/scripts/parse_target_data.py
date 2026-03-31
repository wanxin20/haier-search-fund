#!/usr/bin/env python3
"""标的数据解析脚本 — 从 Excel/CSV 中提取投资标的信息并结构化。"""

from __future__ import annotations

import sys
import json
from typing import Any

import pandas as pd


def parse_targets(file_path: str) -> dict[str, Any]:
    """读取标的数据文件，返回结构化标的列表。

    Excel/CSV 至少包含以下列（名称可模糊匹配）：
    - 企业名称
    - 成立日期/成立年限
    - 营收（万元/亿元）
    - 净利润（万元/亿元）
    - 所属行业

    可选列：融资轮次、估值、专利数量、研发投入占比、员工人数等
    """
    if file_path.endswith(".csv"):
        df = pd.read_csv(file_path)
    elif file_path.endswith((".xlsx", ".xls")):
        df = pd.read_excel(file_path)
    else:
        return {"error": f"不支持的文件格式: {file_path}"}

    # 标准化列名映射
    column_mapping = _detect_columns(df.columns.tolist())

    mapped_cols = set(v for v in column_mapping.values() if v is not None)
    unmapped_cols = [c for c in df.columns if c not in mapped_cols]

    targets: list[dict[str, Any]] = []
    for row in df.itertuples(index=False):
        target: dict[str, Any] = {"raw": {}}
        row_dict = row._asdict()

        for standard_name, actual_col in column_mapping.items():
            if actual_col is not None:
                value = row_dict[actual_col]
                target[standard_name] = _clean_value(value)
                target["raw"][actual_col] = _clean_value(value)

        for col in unmapped_cols:
            target["raw"][col] = _clean_value(row_dict[col])

        targets.append(target)

    result: dict[str, Any] = {
        "total_count": len(targets),
        "columns_detected": column_mapping,
        "columns_unmapped": unmapped_cols,
        "targets": targets,
    }
    return result


def _detect_columns(columns: list[str]) -> dict[str, str | None]:
    """自动检测列名映射关系。"""
    mapping: dict[str, str | None] = {
        "name": None,
        "established_date": None,
        "revenue": None,
        "net_profit": None,
        "industry": None,
        "funding_round": None,
        "valuation": None,
        "patent_count": None,
        "rd_ratio": None,
        "employee_count": None,
        "location": None,
    }

    keywords = {
        "name": ["企业名称", "公司名称", "标的名称", "名称", "company"],
        "established_date": ["成立日期", "成立时间", "注册日期", "成立年限"],
        "revenue": ["营收", "营业收入", "收入", "revenue"],
        "net_profit": ["净利润", "净利", "利润", "profit"],
        "industry": ["行业", "所属行业", "赛道", "industry"],
        "funding_round": ["融资轮次", "轮次", "round"],
        "valuation": ["估值", "valuation"],
        "patent_count": ["专利数", "专利数量", "发明专利", "patent"],
        "rd_ratio": ["研发投入", "研发占比", "研发费用率", "r&d"],
        "employee_count": ["员工数", "人数", "员工", "employee"],
        "location": ["地区", "所在地", "注册地", "省市", "location"],
    }

    for standard_name, kws in keywords.items():
        for col in columns:
            col_lower = col.strip().lower()
            for kw in kws:
                if kw.lower() in col_lower:
                    mapping[standard_name] = col
                    break
            if mapping[standard_name] is not None:
                break

    return mapping


def _clean_value(value: Any) -> str | float | int | None:
    """清洗单元格值。"""
    if pd.isna(value):
        return None
    if isinstance(value, (int, float)):
        return value
    return str(value).strip()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python parse_target_data.py <file_path>", file=sys.stderr)
        sys.exit(1)

    data = parse_targets(sys.argv[1])
    print(json.dumps(data, ensure_ascii=False, indent=2, default=str))
