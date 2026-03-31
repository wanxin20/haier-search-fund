#!/usr/bin/env python3
"""数据采集与清洗脚本 — 从 CSV/Excel 中提取关键财务指标。"""

import sys
import json
import pandas as pd


def collect(file_path: str) -> dict:
    """读取数据文件，返回结构化财务指标。"""
    if file_path.endswith(".csv"):
        df = pd.read_csv(file_path)
    elif file_path.endswith((".xlsx", ".xls")):
        df = pd.read_excel(file_path)
    else:
        return {"error": f"不支持的文件格式: {file_path}"}

    result = {
        "rows": len(df),
        "columns": list(df.columns),
        "summary": df.describe().to_dict(),
    }
    return result


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python collect_data.py <file_path>", file=sys.stderr)
        sys.exit(1)
    data = collect(sys.argv[1])
    print(json.dumps(data, ensure_ascii=False, indent=2))
