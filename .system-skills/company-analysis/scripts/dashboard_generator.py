"""OnePage 核心看板生成工具。

按「概览层 - 维度层 - 明细层」三层设计，生成被投企业可视化看板。

使用方式：
    # 生成核心概览层
    python dashboard_generator.py overview --data company_data.json --output overview.md

    # 生成关键维度层卡片
    python dashboard_generator.py dimensions --data company_data.json --output dimensions.md

    # 生成深度明细层（指定维度）
    python dashboard_generator.py detail --data company_data.json --dimension financial_data --output detail.md

    # 生成完整 OnePage 看板
    python dashboard_generator.py full --data company_data.json --status pre_investment --output onepage.md

    # 生成维度趋势图
    python dashboard_generator.py charts --data company_data.json --output charts/
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


# ── 维度标签与配置 ──────────────────────────────────────────────────

_DIMENSION_LABELS: dict[str, str] = {
    "company_basic": "企业基础画像",
    "industry": "行业",
    "product_business": "产品业务",
    "future_planning": "未来规划",
    "financial_data": "财务数据",
    "equity_funding": "股权与投融资",
    "legal_compliance": "法务合规",
    "company_team": "公司和团队",
    "patent_tech": "专利与技术",
    "human_resources": "人力资源与招聘",
}

DIMENSION_CARDS: dict[str, dict[str, Any]] = {
    "financial_health": {
        "label": "财务健康",
        "indicators": ["revenue_trend_3y", "profit_trend_3y", "gross_margin", "debt_ratio", "current_ratio"],
        "chart": "折线图 + 数值对比表",
    },
    "equity_funding": {
        "label": "股权投融资",
        "indicators": ["shareholder_top5", "controller", "funding_history", "equity_pledge"],
        "chart": "饼图 + 投融资时间轴",
    },
    "legal_compliance": {
        "label": "法务合规",
        "indicators": ["business_status", "litigation_count", "penalty_count", "qualification_completeness"],
        "chart": "状态标签 + 资质清单",
    },
    "patent_tech": {
        "label": "专利技术",
        "indicators": ["patent_total", "invention_ratio", "core_patent_count", "patent_geo_coverage"],
        "chart": "柱状图 + 专利占比饼图",
    },
    "human_resources": {
        "label": "人力资源",
        "indicators": ["employee_total_trend", "role_distribution", "core_management", "recruitment_trend"],
        "chart": "折线图 + 岗位占比饼图",
    },
    "market_operations": {
        "label": "市场运营",
        "indicators": ["market_share", "industry_rank", "top_customer_ratio", "revenue_region"],
        "chart": "柱状图 + 地域分布",
    },
    "supply_chain": {
        "label": "交易供应链",
        "indicators": ["product_revenue_ratio", "collection_rate", "capacity_utilization", "supply_capability"],
        "chart": "饼图 + 数值指标",
    },
    "strategy_planning": {
        "label": "战略规划",
        "indicators": ["short_term_goals", "haier_cooperation", "expansion_direction", "ipo_plan"],
        "chart": "目标进度条 + 合作项目清单",
    },
}

# 项目状态 → 优先展示维度
STATUS_PRIORITY: dict[str, list[str]] = {
    "reserve": ["financial_health", "patent_tech", "market_operations"],
    "pre_investment": ["financial_health", "equity_funding", "legal_compliance"],
    "post_investment": ["financial_health", "strategy_planning", "human_resources"],
    "exit": ["financial_health", "equity_funding", "market_operations"],
}

# 风险/优势预警规则
ALERT_RULES: dict[str, list[dict[str, Any]]] = {
    "risk_high": [
        {"field": "debt_ratio", "op": ">=", "val": 70, "msg": "高负债风险"},
        {"field": "operating_cashflow_negative_years", "op": ">=", "val": 2, "msg": "现金流紧张"},
        {"field": "major_litigation", "op": "==", "val": True, "msg": "法务风险"},
        {"field": "mgmt_turnover_rate", "op": ">=", "val": 30, "msg": "团队不稳定"},
        {"field": "revenue_decline_years", "op": ">=", "val": 2, "msg": "经营下滑"},
    ],
    "risk_medium": [
        {"field": "debt_ratio", "op": ">=", "val": 50, "msg": "负债率偏高"},
        {"field": "gross_margin_below_avg", "op": "==", "val": True, "msg": "盈利能力偏弱"},
        {"field": "equity_pledge", "op": "==", "val": True, "msg": "股权风险"},
        {"field": "data_missing_rate", "op": ">=", "val": 20, "msg": "数据不完整"},
    ],
    "advantage": [
        {"field": "market_rank", "op": "<=", "val": 3, "msg": "行业领先"},
        {"field": "revenue_yoy", "op": ">=", "val": 30, "msg": "高速成长"},
        {"field": "invention_ratio", "op": ">=", "val": 60, "msg": "技术壁垒强"},
        {"field": "haier_deep_cooperation", "op": "==", "val": True, "msg": "生态协同优势"},
    ],
}


_MPL_CACHE: dict[str, Any] = {}


def _init_matplotlib():
    """初始化 matplotlib 并返回 plt 模块，未安装则返回 None。结果会被缓存。"""
    if "plt" in _MPL_CACHE:
        return _MPL_CACHE["plt"]
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        plt.rcParams["font.family"] = "SimHei"
        plt.rcParams["axes.unicode_minus"] = False
        _MPL_CACHE["plt"] = plt
        return plt
    except ImportError:
        print("⚠️ matplotlib 未安装，跳过图表生成")
        _MPL_CACHE["plt"] = None
        return None


# ── 概览层生成 ──────────────────────────────────────────────────────

def generate_overview(data: dict[str, Any]) -> str:
    """生成核心概览层（第一层）。"""
    dims = data.get("dimensions", {})
    basic = dims.get("company_basic", {})
    financial = dims.get("financial_data", {})
    equity = dims.get("equity_funding", {})
    patent = dims.get("patent_tech", {})

    company_name = basic.get("company_name", data.get("company_name", "未知"))
    credit_code = basic.get("credit_code", "-")
    founded = basic.get("founded_date", "-")
    stage = basic.get("development_stage", "-")
    track = basic.get("track_name", "-")

    revenue = financial.get("revenue", "-")
    revenue_yoy = financial.get("revenue_yoy", "-")
    net_margin = financial.get("net_margin", "-")
    debt_ratio = financial.get("debt_ratio", "-")
    cashflow = financial.get("operating_cashflow", "-")
    cashflow_yoy = financial.get("cashflow_yoy", "-")

    patent_total = patent.get("patent_total", "-")
    invention_ratio = patent.get("invention_ratio", "-")

    latest_round = equity.get("latest_round", "-")
    latest_valuation = equity.get("latest_valuation", "-")

    lines = [
        f"# {company_name} — OnePage 核心看板\n",
        f"> 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')} | 数据截止：{data.get('ingested_at', '-')}\n",
        "---\n",
        "## 核心概览\n",
        "```",
        f"【企业基础】{company_name}（{credit_code}）| 成立{founded} | {stage} | {track}",
        f"【核心财务】近1年营收{revenue}（{_format_yoy(revenue_yoy)}）| 净利率{_format_pct(net_margin)} | 资产负债率{_format_pct(debt_ratio)} | 经营现金流{cashflow}（{_format_yoy(cashflow_yoy)}）",
        f"【核心优势】核心专利{patent_total}项（发明占比{_format_pct(invention_ratio)}）",
        f"【核心估值】最新估值{latest_valuation} | 最新轮次{latest_round}",
        "```\n",
    ]

    return "\n".join(lines)


def _format_yoy(val: Any) -> str:
    """格式化同比增速。"""
    if val == "-" or val is None:
        return "-"
    if isinstance(val, (int, float)):
        prefix = "+" if val >= 0 else ""
        return f"{prefix}{val}%"
    return str(val)


def _format_pct(val: Any) -> str:
    """格式化百分比。"""
    if val == "-" or val is None:
        return "-"
    if isinstance(val, (int, float)):
        return f"{val}%"
    return str(val)


# ── 维度层生成 ──────────────────────────────────────────────────────

def generate_dimensions(
    data: dict[str, Any],
    project_status: str | None = None,
) -> str:
    """生成关键维度层卡片（第二层）。"""
    dims = data.get("dimensions", {})
    lines = ["## 关键维度卡片\n"]

    # 按项目状态排序维度卡片
    card_order = list(DIMENSION_CARDS.keys())
    if project_status and project_status in STATUS_PRIORITY:
        priority = STATUS_PRIORITY[project_status]
        card_order = priority + [k for k in card_order if k not in priority]

    for card_key in card_order:
        card_info = DIMENSION_CARDS[card_key]
        label = card_info["label"]
        chart_type = card_info["chart"]

        lines.extend([
            f"### {label}\n",
            f"*可视化形式：{chart_type}*\n",
        ])

        # 根据维度类型生成不同内容
        dim_data = _get_dimension_data(dims, card_key)
        if dim_data:
            lines.append(_render_dimension_card(card_key, dim_data))
        else:
            lines.append("*暂无数据，请上传相关资料*\n")

        lines.append("")

    # 风险/优势预警
    alerts = _evaluate_alerts(dims)
    if alerts:
        lines.extend([
            "---\n",
            "## 风险/优势预警\n",
        ])
        for alert in alerts:
            level_icon = {"risk_high": "🔴", "risk_medium": "🟡", "advantage": "🟢"}.get(alert["level"], "⚪")
            lines.append(f"- {level_icon} **{alert['msg']}**")
        lines.append("")

    return "\n".join(lines)


def _get_dimension_data(dims: dict[str, Any], card_key: str) -> dict[str, Any]:
    """获取维度卡片对应的数据。"""
    # 维度卡片 key 与数据维度 key 的映射
    key_map: dict[str, str] = {
        "financial_health": "financial_data",
        "equity_funding": "equity_funding",
        "legal_compliance": "legal_compliance",
        "patent_tech": "patent_tech",
        "human_resources": "human_resources",
        "market_operations": "market_operations",
        "supply_chain": "supply_chain",
        "strategy_planning": "future_planning",
    }
    data_key = key_map.get(card_key, card_key)
    return dims.get(data_key, {})


def _render_dimension_card(card_key: str, dim_data: dict[str, Any]) -> str:
    """渲染单个维度卡片内容（Markdown 表格）。"""
    if not dim_data:
        return "*暂无数据*\n"

    lines: list[str] = [
        "| 指标 | 数值 |",
        "|------|------|",
    ]

    for key, val in dim_data.items():
        if key.startswith("_"):
            continue
        if isinstance(val, (dict, list)):
            val_str = f"共 {len(val)} 条记录" if isinstance(val, list) else "详见明细"
        else:
            val_str = str(val) if val is not None else "-"
        lines.append(f"| {key} | {val_str} |")

    return "\n".join(lines) + "\n"


def _evaluate_alerts(dims: dict[str, Any]) -> list[dict[str, str]]:
    """根据预警规则评估风险/优势。"""
    alerts: list[dict[str, str]] = []
    financial = dims.get("financial_data", {})
    legal = dims.get("legal_compliance", {})
    patent = dims.get("patent_tech", {})
    hr = dims.get("human_resources", {})
    market = dims.get("market_operations", {})

    # 构建扁平化指标 dict
    flat: dict[str, Any] = {
        **financial,
        **legal,
        **patent,
        **hr,
        **market,
    }

    for level, rules in ALERT_RULES.items():
        for rule in rules:
            field = rule["field"]
            if field not in flat:
                continue
            val = flat[field]
            op = rule["op"]
            threshold = rule["val"]

            triggered = False
            if op == ">=" and isinstance(val, (int, float)):
                triggered = val >= threshold
            elif op == "<=" and isinstance(val, (int, float)):
                triggered = val <= threshold
            elif op == "==":
                triggered = val == threshold

            if triggered:
                alerts.append({"level": level, "msg": rule["msg"]})

    return alerts


# ── 明细层生成 ──────────────────────────────────────────────────────

def generate_detail(
    data: dict[str, Any],
    dimension: str,
) -> str:
    """生成指定维度的深度明细层（第三层）。"""
    dims = data.get("dimensions", {})
    dim_data = dims.get(dimension, {})
    company_name = data.get("company_name", "未知")

    # 维度中文名映射
    dim_label = _DIMENSION_LABELS.get(dimension, dimension)

    lines = [
        f"# {company_name} — {dim_label} 深度明细\n",
        f"> 生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M')}\n",
        "---\n",
    ]

    if not dim_data:
        lines.append(f"*{dim_label} 暂无数据，请上传相关资料。*\n")
        return "\n".join(lines)

    # 遍历维度数据，按子维度/字段生成表格
    for key, val in dim_data.items():
        if key.startswith("_"):
            continue

        if isinstance(val, list):
            # 列表类型数据生成表格
            lines.append(f"## {key}\n")
            if val and isinstance(val[0], dict):
                headers = list(val[0].keys())
                lines.append("| " + " | ".join(headers) + " |")
                lines.append("| " + " | ".join(["---"] * len(headers)) + " |")
                for record in val:
                    row = [str(record.get(h, "-")) for h in headers]
                    lines.append("| " + " | ".join(row) + " |")
            else:
                for item in val:
                    lines.append(f"- {item}")
            lines.append("")
        elif isinstance(val, dict):
            lines.append(f"## {key}\n")
            lines.append("| 字段 | 数值 |")
            lines.append("|------|------|")
            for sub_key, sub_val in val.items():
                lines.append(f"| {sub_key} | {sub_val} |")
            lines.append("")
        else:
            lines.append(f"**{key}**: {val}\n")

    lines.extend([
        "---\n",
        "*支持数据导出：Markdown / Excel / PDF*\n",
    ])

    return "\n".join(lines)


# ── 完整看板生成 ──────────────────────────────────────────────────────

def generate_full_onepage(
    data: dict[str, Any],
    project_status: str | None = None,
) -> str:
    """生成完整 OnePage 看板（三层合一）。"""
    parts = [
        generate_overview(data),
        "---\n",
        generate_dimensions(data, project_status),
    ]
    return "\n".join(parts)


# ── 图表生成 ──────────────────────────────────────────────────────

def generate_financial_trend(data: dict[str, Any], output_path: str) -> None:
    """生成财务趋势图。"""
    plt = _init_matplotlib()
    if plt is None:
        return

    financial = data.get("dimensions", {}).get("financial_data", {})
    time_series = financial.get("time_series", [])

    if not time_series:
        print("⚠️ 无财务时序数据，跳过趋势图生成")
        return

    periods = [r.get("period", "") for r in time_series]
    revenues = [r.get("revenue", 0) for r in time_series]
    profits = [r.get("net_profit", 0) for r in time_series]

    fig, ax1 = plt.subplots(figsize=(14, 8))

    ax1.bar(periods, revenues, color="#2563eb", alpha=0.7, label="营业收入")
    ax1.set_xlabel("报告期", fontsize=12)
    ax1.set_ylabel("营业收入（万元）", fontsize=12, color="#2563eb")

    ax2 = ax1.twinx()
    ax2.plot(periods, profits, "o-", color="#dc2626", linewidth=2, label="净利润")
    ax2.set_ylabel("净利润（万元）", fontsize=12, color="#dc2626")

    fig.legend(loc="upper left", bbox_to_anchor=(0.1, 0.95), fontsize=11)
    plt.title(f"{data.get('company_name', '')} 营收与利润趋势", fontsize=16, fontweight="bold")
    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  📊 财务趋势图已生成: {output_path}")


def generate_equity_pie(data: dict[str, Any], output_path: str) -> None:
    """生成股权结构饼图。"""
    plt = _init_matplotlib()
    if plt is None:
        return

    equity = data.get("dimensions", {}).get("equity_funding", {})
    shareholders = equity.get("shareholders", [])

    if not shareholders:
        print("⚠️ 无股权数据，跳过饼图生成")
        return

    # 取前5大股东，其余归入"其他"
    sorted_sh = sorted(shareholders, key=lambda x: x.get("share_ratio", 0), reverse=True)
    top5 = sorted_sh[:5]
    other_ratio = sum(s.get("share_ratio", 0) for s in sorted_sh[5:])

    labels = [s.get("shareholder_name", "未知") for s in top5]
    sizes = [s.get("share_ratio", 0) for s in top5]
    if other_ratio > 0:
        labels.append("其他")
        sizes.append(other_ratio)

    colors = ["#2563eb", "#7c3aed", "#059669", "#f59e0b", "#dc2626", "#94a3b8"]

    fig, ax = plt.subplots(figsize=(10, 10))
    ax.pie(sizes, labels=labels, autopct="%1.1f%%", colors=colors[:len(labels)],
           startangle=90, textprops={"fontsize": 11})
    ax.set_title(f"{data.get('company_name', '')} 股权结构", fontsize=16, fontweight="bold")

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  📊 股权结构饼图已生成: {output_path}")


# ── CLI 入口 ──────────────────────────────────────────────────────

def _load_json(path: str) -> dict[str, Any]:
    """加载 JSON 文件。"""
    p = Path(path)
    if not p.exists():
        print(f"❌ 文件不存在: {path}")
        sys.exit(1)
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _write_output(content: str, output_path: str) -> None:
    """写入输出文件。"""
    p = Path(output_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(content)


def cmd_overview(args: argparse.Namespace) -> None:
    """生成核心概览层。"""
    data = _load_json(args.data)
    content = generate_overview(data)
    _write_output(content, args.output)
    print(f"✅ 核心概览层已生成: {args.output}")


def cmd_dimensions(args: argparse.Namespace) -> None:
    """生成关键维度层。"""
    data = _load_json(args.data)
    status = getattr(args, "status", None)
    content = generate_dimensions(data, status)
    _write_output(content, args.output)
    print(f"✅ 关键维度层已生成: {args.output}")


def cmd_detail(args: argparse.Namespace) -> None:
    """生成深度明细层。"""
    data = _load_json(args.data)
    content = generate_detail(data, args.dimension)
    _write_output(content, args.output)
    print(f"✅ 深度明细层已生成: {args.output}")


def cmd_full(args: argparse.Namespace) -> None:
    """生成完整 OnePage 看板。"""
    data = _load_json(args.data)
    status = getattr(args, "status", None)
    content = generate_full_onepage(data, status)
    _write_output(content, args.output)
    print(f"✅ 完整 OnePage 看板已生成: {args.output}")


def cmd_charts(args: argparse.Namespace) -> None:
    """生成维度可视化图表。"""
    data = _load_json(args.data)
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    generate_financial_trend(data, str(output_dir / "financial_trend.png"))
    generate_equity_pie(data, str(output_dir / "equity_pie.png"))
    print(f"✅ 图表生成完成 → {output_dir}")


def main() -> None:
    """命令行入口。"""
    parser = argparse.ArgumentParser(description="OnePage 核心看板生成工具")
    subparsers = parser.add_subparsers(dest="command", help="生成命令")

    # overview
    p_overview = subparsers.add_parser("overview", help="生成核心概览层")
    p_overview.add_argument("--data", required=True, help="企业数据 JSON")
    p_overview.add_argument("--output", required=True, help="输出文件路径")
    p_overview.set_defaults(func=cmd_overview)

    # dimensions
    p_dims = subparsers.add_parser("dimensions", help="生成关键维度层")
    p_dims.add_argument("--data", required=True, help="企业数据 JSON")
    p_dims.add_argument("--status", default=None, help="项目状态: reserve/pre_investment/post_investment/exit")
    p_dims.add_argument("--output", required=True, help="输出文件路径")
    p_dims.set_defaults(func=cmd_dimensions)

    # detail
    p_detail = subparsers.add_parser("detail", help="生成深度明细层")
    p_detail.add_argument("--data", required=True, help="企业数据 JSON")
    p_detail.add_argument("--dimension", required=True, help="维度 key")
    p_detail.add_argument("--output", required=True, help="输出文件路径")
    p_detail.set_defaults(func=cmd_detail)

    # full
    p_full = subparsers.add_parser("full", help="生成完整 OnePage 看板")
    p_full.add_argument("--data", required=True, help="企业数据 JSON")
    p_full.add_argument("--status", default=None, help="项目状态")
    p_full.add_argument("--output", required=True, help="输出文件路径")
    p_full.set_defaults(func=cmd_full)

    # charts
    p_charts = subparsers.add_parser("charts", help="生成维度可视化图表")
    p_charts.add_argument("--data", required=True, help="企业数据 JSON")
    p_charts.add_argument("--output", required=True, help="输出目录")
    p_charts.set_defaults(func=cmd_charts)

    args = parser.parse_args()
    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(1)
    args.func(args)


if __name__ == "__main__":
    main()
