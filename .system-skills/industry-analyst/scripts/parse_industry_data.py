#!/usr/bin/env python3
"""产业数据解析脚本 — 从 Excel/CSV 中提取产业层级结构和指标数据。"""

from __future__ import annotations

import sys
import json
from typing import Any

import pandas as pd


def _make_node(
    code: str, name: str, description: str, sort_order: int, *, with_children: bool = False,
) -> dict[str, Any]:
    """构建标准化图谱节点。"""
    node: dict[str, Any] = {
        "code": code,
        "name": name,
        "description": description,
        "sort_order": sort_order,
        "status": "active",
    }
    if with_children:
        node["children"] = []
    return node


def parse_graph_from_excel(file_path: str) -> dict[str, Any]:
    """从 Excel 文件解析产业图谱层级结构。

    Excel 格式要求：
    - 第1列: 一级产业名称
    - 第2列: 二级产业名称
    - 第3列: 三级产业名称（可选）
    - 第4列: 描述（可选）
    """
    if file_path.endswith(".csv"):
        df = pd.read_csv(file_path)
    elif file_path.endswith((".xlsx", ".xls")):
        df = pd.read_excel(file_path)
    else:
        return {"error": f"不支持的文件格式: {file_path}"}

    cols = list(df.columns)
    has_l2 = len(cols) > 1
    has_l3 = len(cols) > 2
    has_desc = len(cols) > 3

    graph: dict[str, Any] = {"levels": []}
    level1_map: dict[str, dict[str, Any]] = {}
    level2_map: dict[str, dict[str, Any]] = {}
    l1_counter = 0
    l2_counters: dict[str, int] = {}
    l3_counters: dict[str, int] = {}

    for row in df.itertuples(index=False):
        l1_name = str(row[0]).strip() if pd.notna(row[0]) else ""
        l2_name = str(row[1]).strip() if has_l2 and pd.notna(row[1]) else ""
        l3_name = str(row[2]).strip() if has_l3 and pd.notna(row[2]) else ""
        desc = str(row[3]).strip() if has_desc and pd.notna(row[3]) else ""

        if not l1_name:
            continue

        if l1_name not in level1_map:
            l1_counter += 1
            node = _make_node(f"L{l1_counter:02d}", l1_name, desc if not l2_name else "", l1_counter, with_children=True)
            level1_map[l1_name] = node
            l2_counters[l1_name] = 0
            graph["levels"].append(node)

        if l2_name:
            l2_key = f"{l1_name}/{l2_name}"
            if l2_key not in level2_map:
                l2_counters[l1_name] += 1
                l1_code = level1_map[l1_name]["code"]
                node = _make_node(f"{l1_code}.{l2_counters[l1_name]:02d}", l2_name, desc if not l3_name else "", l2_counters[l1_name], with_children=True)
                level2_map[l2_key] = node
                l3_counters[l2_key] = 0
                level1_map[l1_name]["children"].append(node)

            if l3_name:
                l3_counters[l2_key] += 1
                l2_code = level2_map[l2_key]["code"]
                node = _make_node(f"{l2_code}.{l3_counters[l2_key]:03d}", l3_name, desc, l3_counters[l2_key])
                level2_map[l2_key]["children"].append(node)

    return graph


def parse_indicators_from_excel(file_path: str) -> dict[str, Any]:
    """从 Excel 文件提取产业指标数据。返回结构化指标摘要。"""
    df = pd.read_excel(file_path)
    result = {
        "rows": len(df),
        "columns": list(df.columns),
        "data": df.fillna("").to_dict(orient="records"),
        "summary": {},
    }
    # 对数值列生成统计摘要
    numeric_cols = df.select_dtypes(include="number").columns.tolist()
    if numeric_cols:
        result["summary"] = df[numeric_cols].describe().to_dict()

    return result


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(
            "用法:\n"
            "  python parse_industry_data.py graph <file_path>     # 解析产业图谱\n"
            "  python parse_industry_data.py indicators <file_path> # 提取指标数据",
            file=sys.stderr,
        )
        sys.exit(1)

    mode = sys.argv[1]
    path = sys.argv[2]

    if mode == "graph":
        data = parse_graph_from_excel(path)
    elif mode == "indicators":
        data = parse_indicators_from_excel(path)
    else:
        print(f"未知模式: {mode}", file=sys.stderr)
        sys.exit(1)

    print(json.dumps(data, ensure_ascii=False, indent=2))
