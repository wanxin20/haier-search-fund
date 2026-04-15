"""风险预警打分工具。

基于统一数据源 + `onepage-config.json` 的 alert_rules，
识别红黄绿三级风险/优势，生成风险清单与综合评分。

使用方式：
    # 默认阈值打分
    python risk_scorer.py score --data data/unified_dataset.json \
        --config assets/onepage-config.json \
        --dims "financial,legal,equity,supply,hr" \
        --output analysis/risk_warnings.json

    # 自定义阈值
    python risk_scorer.py score --data ... --custom-rules config/custom_risk_rules.json \
        --output analysis/risk_warnings.json

    # 生成简报
    python risk_scorer.py report --input analysis/risk_warnings.json \
        --output analysis/risk_warnings.md
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent))
from _common import load_json, write_json, write_text  # noqa: E402


# ── 分级参数默认值 ──────────────────────────────────────────────

BASE_SCORE = 80
RED_DEDUCTION = 15
YELLOW_DEDUCTION = 5
GREEN_ADDITION = 3

GRADE_TABLE = [
    {"min": 85, "max": 100, "grade": "A", "recommendation": "优质标的，建议推进投资"},
    {"min": 70, "max": 84, "grade": "B", "recommendation": "良好标的，关注黄色风险并设置条款"},
    {"min": 55, "max": 69, "grade": "C", "recommendation": "风险较高，必须先解决红色风险"},
    {"min": 0, "max": 54, "grade": "D", "recommendation": "不建议投资，或需根本性改善"},
]

_INDICATOR_MAP: dict[str, tuple[str, str]] = {
    "debt_ratio": ("financial_data", "debt_ratio"),
    "revenue_yoy": ("financial_data", "revenue_yoy"),
    "net_margin": ("financial_data", "net_margin"),
    "gross_margin": ("financial_data", "gross_margin"),
    "rd_expense_ratio": ("financial_data", "rd_expense_ratio"),
    "operating_cashflow_consecutive_negative": ("financial_data", "op_cashflow_negative_years"),
    "revenue_consecutive_decline": ("financial_data", "revenue_decline_years"),
    "gross_margin_decline_pp": ("financial_data", "gross_margin_yoy_pp_decline"),
    "major_litigation": ("legal_compliance", "major_litigation"),
    "major_penalty_3y": ("legal_compliance", "major_penalty_amount_3y"),
    "core_qualification_missing": ("legal_compliance", "core_qualification_missing"),
    "ip_dispute_pending": ("legal_compliance", "ip_dispute_pending"),
    "annual_report_abnormal": ("legal_compliance", "annual_report_abnormal"),
    "controller_pledge_ratio": ("equity_funding", "controller_pledge_ratio"),
    "equity_freeze": ("equity_funding", "equity_freeze"),
    "top10_shareholder_total": ("equity_funding", "top10_shareholder_total"),
    "controller_ratio": ("equity_funding", "controller_ratio"),
    "industrial_capital_backing": ("equity_funding", "industrial_capital_backing"),
    "top3_customer_ratio": ("market_operations", "top3_customer_ratio"),
    "top3_supplier_ratio": ("market_operations", "top3_supplier_ratio"),
    "capacity_utilization": ("supply_chain", "capacity_utilization"),
    "collection_rate": ("supply_chain", "collection_rate"),
    "mgmt_turnover_rate_1y": ("human_resources", "mgmt_turnover_rate_1y"),
    "turnover_rate": ("human_resources", "turnover_rate"),
    "core_turnover_rate": ("human_resources", "core_turnover_rate"),
    "rd_ratio_below_10_for_tech": ("human_resources", "rd_ratio_below_10_for_tech"),
    "avg_years_of_experience": ("human_resources", "avg_years_of_experience"),
    "equity_incentive_core_coverage": ("human_resources", "equity_incentive_core_coverage"),
    "invention_ratio": ("patent_tech", "invention_ratio"),
    "market_rank": ("market_operations", "industry_rank"),
    "haier_deep_cooperation": ("future_planning", "haier_deep_cooperation"),
    "compliance_clean": ("legal_compliance", "compliance_clean"),
    "gross_margin_below_track_avg": ("financial_data", "gross_margin_below_track_avg"),
    "gross_margin_above_track_top3": ("financial_data", "gross_margin_above_track_top3"),
    "ar_turnover_below_50pct_avg": ("financial_data", "ar_turnover_below_50pct_avg"),
    "controller_pledge_ratio_medium": ("equity_funding", "controller_pledge_ratio"),
    "common_litigation_count_1y": ("legal_compliance", "common_litigation_count_1y"),
}


# ── 工具函数 ────────────────────────────────────────────────────

def _get_indicator_value(data: dict[str, Any], indicator: str) -> Any:
    """从统一数据源中取指标值：优先 `_INDICATOR_MAP` 命中，否则按点分路径。"""
    dims = data.get("dimensions", {})
    path = _INDICATOR_MAP.get(indicator)
    if path:
        dim_key, field = path
        return dims.get(dim_key, {}).get(field)

    if "." in indicator:
        obj: Any = dims
        for p in indicator.split("."):
            if not isinstance(obj, dict):
                return None
            obj = obj.get(p)
        return obj

    return None


def _compare(value: Any, operator: str, threshold: Any) -> bool:
    """按操作符对比值与阈值。"""
    if value is None:
        return False
    try:
        if operator == ">=":
            return float(value) >= float(threshold)
        if operator == "<=":
            return float(value) <= float(threshold)
        if operator == ">":
            return float(value) > float(threshold)
        if operator == "<":
            return float(value) < float(threshold)
        if operator == "==":
            return value == threshold
        if operator == "!=":
            return value != threshold
        if operator == "between" and isinstance(threshold, list) and len(threshold) == 2:
            return float(threshold[0]) <= float(value) <= float(threshold[1])
    except (TypeError, ValueError):
        return False
    return False


# ── 主打分函数 ──────────────────────────────────────────────────

def score_risks(
    data: dict[str, Any],
    config: dict[str, Any],
    dimensions_filter: list[str] | None = None,
) -> dict[str, Any]:
    """按规则计算风险/优势清单和综合评分。"""
    alert_rules = config.get("alert_rules", {})
    scoring = config.get("risk_scoring", {})

    base = scoring.get("base_score", BASE_SCORE)
    red_ded = scoring.get("red_deduction", RED_DEDUCTION)
    yel_ded = scoring.get("yellow_deduction", YELLOW_DEDUCTION)
    grn_add = scoring.get("green_addition", GREEN_ADDITION)
    grades = scoring.get("grades", GRADE_TABLE)

    warnings: list[dict[str, Any]] = []

    for level_key, level_name in (("risk_high", "red"), ("risk_medium", "yellow"), ("advantage", "green")):
        for rule in alert_rules.get(level_key, []):
            dim = rule.get("dim")
            if dimensions_filter and dim and dim not in dimensions_filter:
                continue

            indicator = rule["indicator"]
            threshold = rule["threshold"]
            operator = rule["operator"]
            value = _get_indicator_value(data, indicator)

            if _compare(value, operator, threshold):
                warning = {
                    "dimension": dim,
                    "level": level_name,
                    "label": rule["label"],
                    "rule": f"{indicator} {operator} {threshold}",
                    "trigger_value": value,
                    "mitigation": rule.get("mitigation", ""),
                    "evidence_source": f"{dim}.{indicator}",
                    "fetched_at": datetime.now(timezone.utc).astimezone().isoformat(),
                }
                warnings.append(warning)

    # 综合评分
    red_count = sum(1 for w in warnings if w["level"] == "red")
    yellow_count = sum(1 for w in warnings if w["level"] == "yellow")
    green_count = sum(1 for w in warnings if w["level"] == "green")

    score = base - red_count * red_ded - yellow_count * yel_ded + green_count * grn_add
    score = max(0, min(100, score))

    grade_info = next(
        (g for g in grades if g["min"] <= score <= g["max"]),
        {"grade": "?", "recommendation": "未知"},
    )

    return {
        "meta": {
            "company": data.get("meta", {}).get("company", ""),
            "generated_at": datetime.now(timezone.utc).astimezone().isoformat(),
        },
        "overall": {
            "score": score,
            "grade": grade_info["grade"],
            "red_count": red_count,
            "yellow_count": yellow_count,
            "green_count": green_count,
            "recommendation": grade_info["recommendation"],
        },
        "warnings": warnings,
    }


# ── 简报渲染 ────────────────────────────────────────────────────

def render_report_md(result: dict[str, Any]) -> str:
    """生成风险预警简报 Markdown。"""
    meta = result["meta"]
    overall = result["overall"]
    warnings = result["warnings"]

    lines = [
        f"# {meta['company']} 风险预警简报",
        "",
        f"**生成时间**：{meta['generated_at']}",
        f"**综合评分**：{overall['score']}/100（{overall['grade']} 级）",
        f"**投资建议**：{overall['recommendation']}",
        "",
    ]

    red = [w for w in warnings if w["level"] == "red"]
    yellow = [w for w in warnings if w["level"] == "yellow"]
    green = [w for w in warnings if w["level"] == "green"]

    if red:
        lines += [f"## 🔴 高风险（{len(red)} 项）", ""]
        for w in red:
            lines += [
                f"- **{w['label']}** — {w['rule']}",
                f"  - 触发值：{w['trigger_value']}",
                f"  - 应对：{w['mitigation']}",
                "",
            ]

    if yellow:
        lines += [f"## 🟡 关注（{len(yellow)} 项）", ""]
        for w in yellow:
            lines += [f"- **{w['label']}** — {w['rule']}（触发值 {w['trigger_value']}）"]
        lines.append("")

    if green:
        lines += [f"## 🟢 优势（{len(green)} 项）", ""]
        for w in green:
            lines += [f"- **{w['label']}** — {w['rule']}（触发值 {w['trigger_value']}）"]
        lines.append("")

    return "\n".join(lines)


# ── CLI ─────────────────────────────────────────────────────────

def cmd_score(args: argparse.Namespace) -> None:
    """执行风险打分。"""
    data = load_json(Path(args.data))
    config = load_json(Path(args.config))
    custom_rules = load_json(Path(args.custom_rules)) if args.custom_rules else None
    dims = [d.strip() for d in args.dims.split(",") if d.strip()] or None

    if custom_rules:
        # 自定义规则合并
        config.setdefault("alert_rules", {}).update(custom_rules.get("alert_rules", {}))

    result = score_risks(data, config, dims)
    output_path = Path(args.output)
    write_json(result, output_path)

    md_path = output_path.with_suffix(".md")
    write_text(render_report_md(result), md_path)

    overall = result["overall"]
    print(f"\n🎯 {result['meta']['company']} 风险预警")
    print(f"   综合评分：{overall['score']}/100（{overall['grade']} 级）")
    print(f"   🔴 高风险 {overall['red_count']} | 🟡 关注 {overall['yellow_count']} | 🟢 优势 {overall['green_count']}")
    print(f"   💡 建议：{overall['recommendation']}")
    print(f"\n✅ JSON: {output_path}")
    print(f"✅ MD: {md_path}")


def cmd_report(args: argparse.Namespace) -> None:
    """生成简报（从已有 JSON）。"""
    result = load_json(Path(args.input))
    md = render_report_md(result)
    write_text(md, args.output)
    print(f"✅ 简报已生成：{args.output}")


def main() -> None:
    parser = argparse.ArgumentParser(description="风险预警打分工具")
    sub = parser.add_subparsers(dest="command")

    p_score = sub.add_parser("score", help="风险打分")
    p_score.add_argument("--data", required=True)
    p_score.add_argument("--config", required=True)
    p_score.add_argument("--dims", default="", help="逗号分隔维度过滤")
    p_score.add_argument("--custom-rules", default=None)
    p_score.add_argument("--output", required=True)
    p_score.set_defaults(func=cmd_score)

    p_rep = sub.add_parser("report", help="生成简报")
    p_rep.add_argument("--input", required=True)
    p_rep.add_argument("--output", required=True)
    p_rep.set_defaults(func=cmd_report)

    args = parser.parse_args()
    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(1)
    args.func(args)


if __name__ == "__main__":
    main()
