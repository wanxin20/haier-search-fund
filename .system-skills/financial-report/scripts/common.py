#!/usr/bin/env python3
"""财务报告技能公共工具模块 — 提取跨脚本共享的辅助函数。"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any


def safe_get(fields: dict[str, Any], key: str, default: float = 0.0) -> float:
    """安全获取字段数值，非数值或缺失时返回 default。"""
    val = fields.get(key)
    if val is None:
        return default
    try:
        return float(val)
    except (ValueError, TypeError):
        return default


def pct(numerator: float, denominator: float) -> float | None:
    """计算百分比，分母为零时返回 None。"""
    if denominator == 0:
        return None
    return round(numerator / denominator * 100, 2)


def growth_rate(current: float, previous: float) -> float | None:
    """计算增长率，基期为零时返回 None。"""
    if previous == 0:
        return None
    return round((current - previous) / abs(previous) * 100, 2)


def parse_number(val: Any) -> float | None:
    """将字符串数值（可能含逗号、百分号等）解析为 float，失败返回 None。"""
    if val is None:
        return None
    s = str(val).replace(",", "").replace("，", "").replace("%", "").strip()
    if not s or s in ("—", "-", "/", "N/A", "nan"):
        return None
    try:
        return round(float(s), 2)
    except (ValueError, TypeError):
        return None


def count_statuses(results: list[dict[str, Any]]) -> dict[str, int]:
    """一次遍历统计校验结果各状态计数。"""
    counter: Counter[str] = Counter()
    for r in results:
        counter[r.get("status", "unknown")] += 1
    return {
        "total_checks": len(results),
        "passed": counter.get("pass", 0),
        "warnings": counter.get("warning", 0),
        "errors": counter.get("error", 0),
        "missing_fields": counter.get("missing", 0),
    }


def write_json_output(result: Any, output_path: str | None, label: str = "结果") -> None:
    """将结果序列化为 JSON 并输出到文件或 stdout。"""
    output_json = json.dumps(result, ensure_ascii=False, indent=2)
    if output_path:
        Path(output_path).write_text(output_json, encoding="utf-8")
        print(f"{label}已保存至: {output_path}")
    else:
        print(output_json)
