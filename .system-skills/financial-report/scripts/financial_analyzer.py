#!/usr/bin/env python3
"""财务经营分析脚本 — 六大维度指标计算、趋势分析与报告生成。"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from common import growth_rate, parse_number, pct, safe_get, write_json_output


# ── 盈利能力分析 ─────────────────────────────────────────────

def analyze_profitability(
    income: dict[str, Any],
    balance: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """计算盈利能力指标。"""
    revenue = safe_get(income, "营业收入")
    cost = safe_get(income, "营业成本")
    net_profit = safe_get(income, "净利润")

    result: dict[str, Any] = {
        "毛利率": pct(revenue - cost, revenue),
        "净利率": pct(net_profit, revenue),
    }

    if balance:
        total_equity = safe_get(balance, "所有者权益合计")
        total_assets = safe_get(balance, "资产总计")
        result["ROE"] = pct(net_profit, total_equity)
        result["ROA"] = pct(net_profit, total_assets)

    return result


# ── 偿债能力分析 ─────────────────────────────────────────────

def analyze_solvency(balance: dict[str, Any], income: dict[str, Any] | None = None) -> dict[str, Any]:
    """计算偿债能力指标。"""
    total_assets = safe_get(balance, "资产总计")
    total_liabilities = safe_get(balance, "负债合计")
    current_assets = safe_get(balance, "流动资产合计")
    current_liabilities = safe_get(balance, "流动负债合计")
    inventory = safe_get(balance, "存货")
    short_term_borrowings = safe_get(balance, "短期借款")

    result: dict[str, Any] = {
        "资产负债率": pct(total_liabilities, total_assets),
        "流动比率": round(current_assets / current_liabilities, 2) if current_liabilities else None,
        "速动比率": (
            round((current_assets - inventory) / current_liabilities, 2)
            if current_liabilities else None
        ),
        "短期借款占流动负债比": pct(short_term_borrowings, current_liabilities),
    }

    if income:
        total_profit = safe_get(income, "利润总额")
        finance_exp = safe_get(income, "财务费用")
        if finance_exp > 0:
            result["利息保障倍数"] = round((total_profit + finance_exp) / finance_exp, 2)

    return result


# ── 运营能力分析 ─────────────────────────────────────────────

def analyze_operations(
    income: dict[str, Any],
    balance: dict[str, Any],
) -> dict[str, Any]:
    """计算运营能力指标。"""
    revenue = safe_get(income, "营业收入")
    cost = safe_get(income, "营业成本")
    receivables = safe_get(balance, "应收账款")
    inventory = safe_get(balance, "存货")
    total_assets = safe_get(balance, "资产总计")

    result: dict[str, Any] = {}

    if receivables > 0:
        ar_turnover = round(revenue / receivables, 2)
        result["应收账款周转率"] = ar_turnover
        result["应收账款周转天数"] = round(365 / ar_turnover, 1) if ar_turnover > 0 else None
    if inventory > 0:
        result["存货周转率"] = round(cost / inventory, 2)
    if total_assets > 0:
        result["总资产周转率"] = round(revenue / total_assets, 2)

    return result


# ── 现金流分析 ───────────────────────────────────────────────

def analyze_cashflow(
    cashflow: dict[str, Any],
    income: dict[str, Any] | None = None,
    balance: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """计算现金流健康度指标。"""
    op = safe_get(cashflow, "经营活动产生的现金流量净额")
    inv = safe_get(cashflow, "投资活动产生的现金流量净额")
    fin = safe_get(cashflow, "筹资活动产生的现金流量净额")

    result: dict[str, Any] = {
        "经营活动现金流净额": op,
        "投资活动现金流净额": inv,
        "筹资活动现金流净额": fin,
    }

    if income:
        net_profit = safe_get(income, "净利润")
        if net_profit != 0:
            result["现金流与净利润比"] = round(op / net_profit, 2)

    if balance:
        cash = safe_get(balance, "货币资金")
        stb = safe_get(balance, "短期借款")
        if stb > 0:
            result["货币资金/短期借款"] = round(cash / stb, 2)

    return result


# ── 成长能力分析（需要多期数据） ──────────────────────────────

def analyze_growth(
    current_income: dict[str, Any],
    previous_income: dict[str, Any],
    current_balance: dict[str, Any] | None = None,
    previous_balance: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """计算成长能力指标（需要本期和上期数据）。"""
    result: dict[str, Any] = {
        "营业收入增长率": growth_rate(
            safe_get(current_income, "营业收入"),
            safe_get(previous_income, "营业收入"),
        ),
        "净利润增长率": growth_rate(
            safe_get(current_income, "净利润"),
            safe_get(previous_income, "净利润"),
        ),
    }

    if current_balance and previous_balance:
        result["总资产增长率"] = growth_rate(
            safe_get(current_balance, "资产总计"),
            safe_get(previous_balance, "资产总计"),
        )
        result["所有者权益增长率"] = growth_rate(
            safe_get(current_balance, "所有者权益合计"),
            safe_get(previous_balance, "所有者权益合计"),
        )

    return result


# ── 偏差分析 ─────────────────────────────────────────────────

_DEVIATION_KEYS = ["营业收入", "净利润", "毛利率", "营业成本"]


def analyze_deviation(
    actual: dict[str, Any],
    forecast: dict[str, Any],
) -> list[dict[str, Any]]:
    """实际 vs 预测偏差分析。"""
    results: list[dict[str, Any]] = []

    for key in _DEVIATION_KEYS:
        actual_val = parse_number(actual.get(key))
        forecast_val = parse_number(forecast.get(key))
        if actual_val is None or forecast_val is None:
            continue

        results.append({
            "指标": key,
            "实际值": actual_val,
            "预测值": forecast_val,
            "达成率": pct(actual_val, forecast_val),
            "偏离值": round(actual_val - forecast_val, 2),
        })

    return results


# ── 综合分析入口 ─────────────────────────────────────────────

def full_analysis(parsed_data: dict[str, Any]) -> dict[str, Any]:
    """对解析后的财报数据执行全维度分析。"""
    balance: dict[str, Any] = {}
    income: dict[str, Any] = {}
    cashflow: dict[str, Any] = {}

    for stmt in parsed_data.get("statements", []):
        t = stmt.get("statement_type", "")
        fields = stmt.get("fields", {})
        if t == "balance_sheet":
            balance = fields
        elif t == "income_statement":
            income = fields
        elif t == "cashflow_statement":
            cashflow = fields

    analysis: dict[str, Any] = {
        "source_file": parsed_data.get("source_file", ""),
    }

    if income:
        analysis["盈利能力"] = analyze_profitability(income, balance or None)
    if balance:
        analysis["偿债能力"] = analyze_solvency(balance, income or None)
    if income and balance:
        analysis["运营能力"] = analyze_operations(income, balance)
    if cashflow:
        analysis["现金流健康度"] = analyze_cashflow(
            cashflow, income or None, balance or None
        )

    return analysis


def main() -> None:
    parser = argparse.ArgumentParser(description="AI 财务经营分析")
    sub = parser.add_subparsers(dest="command")

    p_analyze = sub.add_parser("analyze", help="执行全维度分析")
    p_analyze.add_argument("--file", required=True, help="解析后的 JSON 文件路径")
    p_analyze.add_argument("--output", default=None, help="输出 JSON 文件路径")

    p_dev = sub.add_parser("deviation", help="实际 vs 预测偏差分析")
    p_dev.add_argument("--actual", required=True, help="实际数据 JSON 文件")
    p_dev.add_argument("--forecast", required=True, help="预测数据 JSON 文件")
    p_dev.add_argument("--output", default=None, help="输出 JSON 文件路径")

    args = parser.parse_args()

    if args.command == "analyze":
        data = json.loads(Path(args.file).read_text(encoding="utf-8"))
        result = full_analysis(data)
        write_json_output(result, args.output, "分析结果")

    elif args.command == "deviation":
        actual = json.loads(Path(args.actual).read_text(encoding="utf-8"))
        forecast = json.loads(Path(args.forecast).read_text(encoding="utf-8"))
        result = analyze_deviation(actual, forecast)
        write_json_output(result, args.output, "偏差分析结果")

    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
