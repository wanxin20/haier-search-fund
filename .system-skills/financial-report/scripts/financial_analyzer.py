#!/usr/bin/env python3
"""财务经营分析脚本 — 十一大维度指标计算、趋势分析与报告生成。"""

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


# ── 历史业绩验证 ───────────────────────────────────────────────

def analyze_historical_verification(
    actual_periods: list[dict[str, Any]],
    forecast_periods: list[dict[str, Any]],
) -> dict[str, Any]:
    """历史业绩验证：逐期对比实际 vs 承诺业绩，评估业绩兑现能力。"""
    results: list[dict[str, Any]] = []
    consecutive_met = 0
    cumulative_actual_revenue = 0.0
    cumulative_forecast_revenue = 0.0
    cumulative_actual_profit = 0.0
    cumulative_forecast_profit = 0.0

    for actual, forecast in zip(actual_periods, forecast_periods):
        period = actual.get("period", "")
        revenue_actual = safe_get(actual, "营业收入")
        revenue_forecast = safe_get(forecast, "营业收入")
        profit_actual = safe_get(actual, "净利润")
        profit_forecast = safe_get(forecast, "净利润")

        cumulative_actual_revenue += revenue_actual
        cumulative_forecast_revenue += revenue_forecast
        cumulative_actual_profit += profit_actual
        cumulative_forecast_profit += profit_forecast

        revenue_rate = pct(revenue_actual, revenue_forecast)
        profit_rate = pct(profit_actual, profit_forecast)
        met = revenue_rate is not None and revenue_rate >= 90

        if met:
            consecutive_met += 1
        else:
            consecutive_met = 0

        results.append({
            "period": period,
            "营收达成率": revenue_rate,
            "净利润达成率": profit_rate,
            "达标": met,
        })

    return {
        "period_results": results,
        "连续达标期数": consecutive_met,
        "累计营收达成率": pct(cumulative_actual_revenue, cumulative_forecast_revenue),
        "累计利润达成率": pct(cumulative_actual_profit, cumulative_forecast_profit),
    }


# ── 资产质量分析 ───────────────────────────────────────────────

def analyze_asset_quality(balance: dict[str, Any]) -> dict[str, Any]:
    """资产质量分析：评估资产结构健康度与减值风险。"""
    total_assets = safe_get(balance, "资产总计")
    if total_assets == 0:
        return {"error": "资产总计为零，无法计算"}

    return {
        "应收账款占总资产比": pct(safe_get(balance, "应收账款"), total_assets),
        "存货占总资产比": pct(safe_get(balance, "存货"), total_assets),
        "固定资产占总资产比": pct(safe_get(balance, "固定资产"), total_assets),
        "无形资产占总资产比": pct(safe_get(balance, "无形资产"), total_assets),
        "流动资产占比": pct(safe_get(balance, "流动资产合计"), total_assets),
    }


# ── 估值基础分析 ───────────────────────────────────────────────

def analyze_valuation(
    income: dict[str, Any],
    balance: dict[str, Any],
    valuation_inputs: dict[str, Any],
) -> dict[str, Any]:
    """估值基础分析：计算 P/E、P/B、P/S、EV/EBITDA 等参考指标。"""
    investment_val = safe_get(valuation_inputs, "投资估值")
    net_profit = safe_get(income, "净利润")
    total_equity = safe_get(balance, "所有者权益合计")
    revenue = safe_get(income, "营业收入")
    operating_profit = safe_get(income, "营业利润")
    depreciation = safe_get(valuation_inputs, "折旧摊销")
    cash = safe_get(balance, "货币资金")
    total_debt = (
        safe_get(balance, "短期借款")
        + safe_get(balance, "长期借款")
        + safe_get(balance, "应付债券")
    )

    ebitda = operating_profit + depreciation
    result: dict[str, Any] = {"EBITDA": round(ebitda, 2)}

    if investment_val > 0:
        if net_profit > 0:
            result["P/E"] = round(investment_val / net_profit, 2)
        if total_equity > 0:
            result["P/B"] = round(investment_val / total_equity, 2)
        if revenue > 0:
            result["P/S"] = round(investment_val / revenue, 2)
        ev = investment_val + total_debt - cash
        if ebitda > 0:
            result["EV/EBITDA"] = round(ev / ebitda, 2)

    return result


# ── 协同效应量化 ───────────────────────────────────────────────

def analyze_synergy(
    income: dict[str, Any],
    synergy_inputs: dict[str, Any],
) -> dict[str, Any]:
    """协同效应量化：计算与集团业务的协同指标。"""
    revenue = safe_get(income, "营业收入")
    cost = safe_get(income, "营业成本")
    related_revenue = safe_get(synergy_inputs, "关联交易收入")
    cost_savings = safe_get(synergy_inputs, "协同节约成本")

    result: dict[str, Any] = {
        "收入协同贡献": pct(related_revenue, revenue),
        "成本协同节约": pct(cost_savings, cost),
        "综合协同价值": round(related_revenue + cost_savings, 2),
    }

    group_procurement = safe_get(synergy_inputs, "集团渠道采购额")
    group_sales = safe_get(synergy_inputs, "集团渠道销售额")
    if group_procurement > 0 or group_sales > 0:
        result["采购协同率"] = pct(group_procurement, cost)
        result["渠道协同率"] = pct(group_sales, revenue)

    return result


# ── 复盘投入产出 ───────────────────────────────────────────────

def analyze_roi_review(
    investment_inputs: dict[str, Any],
    current_income: dict[str, Any] | None = None,
    initial_income: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """复盘投入产出：计算 ROI、MOIC、年化收益率等投资回报指标。"""
    cost = safe_get(investment_inputs, "投资成本")
    current_val = safe_get(investment_inputs, "当前估值")

    if cost == 0:
        return {"error": "投资成本为零，无法计算"}

    result: dict[str, Any] = {
        "ROI": pct(current_val - cost, cost),
        "MOIC": round(current_val / cost, 2),
        "持有期收益": round(current_val - cost, 2),
    }

    holding_years = safe_get(investment_inputs, "持有年限")
    if holding_years > 0 and current_val > 0:
        result["年化收益率"] = round(
            ((current_val / cost) ** (1 / holding_years) - 1) * 100, 2
        )

    if current_income and initial_income:
        revenue_delta = (
            safe_get(current_income, "营业收入")
            - safe_get(initial_income, "营业收入")
        )
        profit_delta = (
            safe_get(current_income, "净利润")
            - safe_get(initial_income, "净利润")
        )
        result["每元投资创造营收"] = round(revenue_delta / cost, 2)
        result["每元投资创造利润"] = round(profit_delta / cost, 2)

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

    # ── 扩展维度（基于三表数据） ──────────────────────────────
    if balance:
        analysis["资产质量"] = analyze_asset_quality(balance)

    # ── 扩展维度（需要外部输入参数，仅在数据存在时执行） ────────
    valuation_inputs = parsed_data.get("valuation_inputs", {})
    if valuation_inputs and income and balance:
        analysis["估值基础"] = analyze_valuation(income, balance, valuation_inputs)

    synergy_inputs = parsed_data.get("synergy_inputs", {})
    if synergy_inputs and income:
        analysis["协同效应"] = analyze_synergy(income, synergy_inputs)

    investment_inputs = parsed_data.get("investment_inputs", {})
    if investment_inputs:
        initial_income = parsed_data.get("initial_income")
        analysis["复盘投入产出"] = analyze_roi_review(
            investment_inputs,
            current_income=income or None,
            initial_income=initial_income,
        )

    # 历史业绩验证（需要多期实际数据与承诺数据）
    actual_periods = parsed_data.get("actual_periods", [])
    forecast_periods = parsed_data.get("forecast_periods", [])
    if actual_periods and forecast_periods:
        analysis["历史业绩验证"] = analyze_historical_verification(
            actual_periods, forecast_periods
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

    p_hist = sub.add_parser("historical-verify", help="历史业绩验证")
    p_hist.add_argument("--actual", required=True, help="实际数据 JSON（含 periods 数组）")
    p_hist.add_argument("--forecast", required=True, help="承诺数据 JSON（含 periods 数组）")
    p_hist.add_argument("--output", default=None, help="输出 JSON 文件路径")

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

    elif args.command == "historical-verify":
        actual_data = json.loads(Path(args.actual).read_text(encoding="utf-8"))
        forecast_data = json.loads(Path(args.forecast).read_text(encoding="utf-8"))
        result = analyze_historical_verification(
            actual_data.get("periods", []),
            forecast_data.get("periods", []),
        )
        write_json_output(result, args.output, "历史业绩验证结果")

    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
