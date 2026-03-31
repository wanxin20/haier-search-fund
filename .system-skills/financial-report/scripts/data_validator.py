#!/usr/bin/env python3
"""财报数据校验脚本 — 逻辑校验、数值校验、完整性校验。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from common import count_statuses, pct, safe_get, write_json_output

# ── 必填字段定义 ──────────────────────────────────────────────

REQUIRED_FIELDS: dict[str, list[str]] = {
    "balance_sheet": [
        "货币资金", "应收账款", "存货", "流动资产合计", "固定资产",
        "资产总计", "短期借款", "应付账款", "流动负债合计", "负债合计",
        "实收资本", "未分配利润", "所有者权益合计",
    ],
    "income_statement": [
        "营业收入", "营业成本", "营业利润", "利润总额", "所得税费用", "净利润",
    ],
    "cashflow_statement": [
        "经营活动产生的现金流量净额", "投资活动产生的现金流量净额",
        "筹资活动产生的现金流量净额", "现金及现金等价物净增加额",
    ],
}

# 各规则的容差阈值（万元），与 references/financial-validation-rules.md 一致
_TOLERANCE_STRICT = 0.01
_TOLERANCE_LOOSE = 1.0


def validate_logic(
    statement_type: str,
    fields: dict[str, Any],
) -> list[dict[str, Any]]:
    """执行逻辑校验（三表联动），返回校验结果列表。"""
    results: list[dict[str, Any]] = []

    if statement_type == "balance_sheet":
        total_assets = safe_get(fields, "资产总计")
        total_liabilities = safe_get(fields, "负债合计")
        total_equity = safe_get(fields, "所有者权益合计")
        diff = abs(total_assets - total_liabilities - total_equity)
        results.append({
            "rule_id": "L-01",
            "rule_name": "资产负债表平衡",
            "status": "pass" if diff <= _TOLERANCE_STRICT else "error",
            "expected": total_assets,
            "actual": round(total_liabilities + total_equity, 2),
            "difference": round(diff, 2),
            "message": (
                f"资产总计({total_assets}) vs "
                f"负债({total_liabilities}) + 权益({total_equity})，"
                f"差异 {round(diff, 2)} 万元"
            ),
        })

        current = safe_get(fields, "流动资产合计")
        non_current = safe_get(fields, "非流动资产合计")
        if current > 0 or non_current > 0:
            diff2 = abs(total_assets - current - non_current)
            results.append({
                "rule_id": "L-04",
                "rule_name": "资产总计勾稽",
                "status": "pass" if diff2 <= _TOLERANCE_STRICT else "error",
                "difference": round(diff2, 2),
                "message": (
                    f"流动资产({current}) + 非流动资产({non_current}) "
                    f"vs 资产总计({total_assets})，差异 {round(diff2, 2)}"
                ),
            })

    elif statement_type == "income_statement":
        total_profit = safe_get(fields, "利润总额")
        tax = safe_get(fields, "所得税费用")
        net_profit = safe_get(fields, "净利润")
        diff = abs(net_profit - (total_profit - tax))
        results.append({
            "rule_id": "L-12",
            "rule_name": "净利润勾稽",
            "status": "pass" if diff <= _TOLERANCE_STRICT else "error",
            "difference": round(diff, 2),
            "message": (
                f"利润总额({total_profit}) - 所得税({tax}) "
                f"vs 净利润({net_profit})，差异 {round(diff, 2)}"
            ),
        })

    elif statement_type == "cashflow_statement":
        op = safe_get(fields, "经营活动产生的现金流量净额")
        inv = safe_get(fields, "投资活动产生的现金流量净额")
        fin = safe_get(fields, "筹资活动产生的现金流量净额")
        net = safe_get(fields, "现金及现金等价物净增加额")
        diff = abs(net - (op + inv + fin))
        results.append({
            "rule_id": "L-23",
            "rule_name": "现金净增加额勾稽",
            "status": "pass" if diff <= _TOLERANCE_STRICT else "error",
            "difference": round(diff, 2),
            "message": (
                f"经营({op}) + 投资({inv}) + 筹资({fin}) "
                f"vs 净增加额({net})，差异 {round(diff, 2)}"
            ),
        })

    return results


def validate_values(
    statement_type: str,
    fields: dict[str, Any],
) -> list[dict[str, Any]]:
    """执行数值合理性校验。"""
    results: list[dict[str, Any]] = []

    if statement_type == "income_statement":
        revenue = safe_get(fields, "营业收入")
        cost = safe_get(fields, "营业成本")
        net_profit = safe_get(fields, "净利润")

        if revenue > 0:
            gross_margin = pct(revenue - cost, revenue)
            net_margin = pct(net_profit, revenue)

            if gross_margin is not None and gross_margin > 80:
                results.append({
                    "rule_id": "V-01",
                    "rule_name": "毛利率异常高",
                    "status": "warning",
                    "value": gross_margin,
                    "threshold": 80,
                    "message": f"毛利率 {gross_margin}%，远超 80% 阈值",
                })
            if gross_margin is not None and gross_margin < 0:
                results.append({
                    "rule_id": "V-02",
                    "rule_name": "毛利率为负",
                    "status": "warning",
                    "value": gross_margin,
                    "message": f"毛利率 {gross_margin}%，营业成本超过营业收入",
                })
            if net_margin is not None and (net_margin > 50 or net_margin < -100):
                results.append({
                    "rule_id": "V-03",
                    "rule_name": "净利率异常",
                    "status": "warning",
                    "value": net_margin,
                    "message": f"净利率 {net_margin}%，超出合理范围",
                })

    elif statement_type == "balance_sheet":
        total_assets = safe_get(fields, "资产总计")
        total_liabilities = safe_get(fields, "负债合计")

        if total_assets > 0:
            debt_ratio = pct(total_liabilities, total_assets)
            if debt_ratio is not None and debt_ratio > 95:
                results.append({
                    "rule_id": "V-04",
                    "rule_name": "资产负债率异常",
                    "status": "warning",
                    "value": debt_ratio,
                    "threshold": 95,
                    "message": f"资产负债率 {debt_ratio}%，接近资不抵债",
                })

    return results


def validate_completeness(
    statement_type: str,
    fields: dict[str, Any],
) -> list[dict[str, Any]]:
    """执行完整性校验（必填字段检查）。"""
    required = REQUIRED_FIELDS.get(statement_type, [])
    return [
        {
            "rule_id": "C-MISSING",
            "rule_name": "必填字段缺失",
            "status": "missing",
            "field": f,
            "message": f"缺失必填字段: {f}",
        }
        for f in required
        if f not in fields or fields[f] is None
    ]


def validate_statement(
    statement_type: str,
    fields: dict[str, Any],
    checks: list[str] | None = None,
) -> dict[str, Any]:
    """对单个报表执行全量或指定类型校验。"""
    if checks is None:
        checks = ["logic", "values", "completeness"]

    all_results: list[dict[str, Any]] = []

    if "logic" in checks:
        all_results.extend(validate_logic(statement_type, fields))
    if "values" in checks:
        all_results.extend(validate_values(statement_type, fields))
    if "completeness" in checks:
        all_results.extend(validate_completeness(statement_type, fields))

    return {
        "statement_type": statement_type,
        "validation_summary": count_statuses(all_results),
        "details": all_results,
    }


def validate_all(parsed_data: dict[str, Any], checks: list[str] | None = None) -> dict[str, Any]:
    """对解析后的全部报表执行校验。"""
    statements = parsed_data.get("statements", [])
    results: list[dict[str, Any]] = []

    for stmt in statements:
        stmt_type = stmt.get("statement_type", "unknown")
        fields = stmt.get("fields", {})
        if stmt_type == "unknown" or not fields:
            continue
        results.append(validate_statement(stmt_type, fields, checks))

    # 单次遍历汇总
    total = passed = warnings = errors = missing = 0
    for r in results:
        s = r["validation_summary"]
        total += s["total_checks"]
        passed += s["passed"]
        warnings += s["warnings"]
        errors += s["errors"]
        missing += s["missing_fields"]

    return {
        "source_file": parsed_data.get("source_file", ""),
        "overall_summary": {
            "total_checks": total,
            "passed": passed,
            "warnings": warnings,
            "errors": errors,
            "missing_fields": missing,
            "status": "通过" if errors == 0 and missing == 0 else "部分异常",
        },
        "statement_results": results,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="财报数据校验")
    sub = parser.add_subparsers(dest="command")

    p_val = sub.add_parser("validate", help="校验财报数据")
    p_val.add_argument("--file", required=True, help="解析后的 JSON 文件路径")
    p_val.add_argument(
        "--check",
        default=None,
        choices=["logic", "values", "completeness"],
        help="指定校验类型（默认全部）",
    )
    p_val.add_argument("--output", default=None, help="输出 JSON 文件路径")

    args = parser.parse_args()

    if args.command == "validate":
        data = json.loads(Path(args.file).read_text(encoding="utf-8"))
        checks = [args.check] if args.check else None
        result = validate_all(data, checks)
        write_json_output(result, args.output, "校验结果")
    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
