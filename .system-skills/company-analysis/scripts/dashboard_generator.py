"""OnePage 核心看板生成工具。

按「概览层 - 维度层 - 明细层」三层设计，生成被投企业可视化看板。
支持项目状态（储备/投前/投后/退出）适配视图、红黄绿预警、钻取链接。

使用方式：
    # 第一层核心概览
    python dashboard_generator.py overview --data data/unified_dataset.json \
        --config assets/onepage-config.json --output dashboard/overview.md

    # 第二层 8 维度卡片
    python dashboard_generator.py dimensions --data ... --config ... \
        --output dashboard/dimensions/

    # 第三层 10 维度明细
    python dashboard_generator.py details --data ... --output dashboard/details/

    # 可视化图表
    python dashboard_generator.py charts --data ... --output dashboard/charts/

    # 红黄绿预警 JSON
    python dashboard_generator.py alerts --data ... --config ... \
        --output dashboard/alerts.json

    # 项目状态适配视图
    python dashboard_generator.py state-view --data ... --status pre_investment \
        --output dashboard/state_views/pre_investment.md

    # 完整看板（一键全部生成）
    python dashboard_generator.py full --data ... --config ... --output dashboard/
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent))
from _common import (  # noqa: E402
    DIMENSION_LABELS,
    get_company_name,
    init_matplotlib,
    load_json,
    write_json,
    write_text,
)
from risk_scorer import score_risks  # noqa: E402

# 维度卡片 key → 数据维度 key
CARD_DIM_MAP: dict[str, str] = {
    "financial_health": "financial_data",
    "equity_funding": "equity_funding",
    "legal_compliance": "legal_compliance",
    "patent_tech": "patent_tech",
    "human_resources": "human_resources",
    "market_operations": "market_operations",
    "supply_chain": "supply_chain",
    "strategy_planning": "future_planning",
}


def _format_yoy(val: Any) -> str:
    if val in (None, "-", ""):
        return "-"
    if isinstance(val, (int, float)):
        return f"{'+' if val >= 0 else ''}{val}%"
    return str(val)


def _format_pct(val: Any) -> str:
    if val in (None, "-", ""):
        return "-"
    if isinstance(val, (int, float)):
        return f"{val}%"
    return str(val)


# ── 第一层：核心概览 ────────────────────────────────────────────

def generate_overview(data: dict[str, Any]) -> str:
    """生成第一层核心概览（4 组 10 项）。"""
    dims = data.get("dimensions", {})
    basic = dims.get("company_basic", {})
    financial = dims.get("financial_data", {})
    equity = dims.get("equity_funding", {})
    patent = dims.get("patent_tech", {})
    market = dims.get("market_operations", {})
    future = dims.get("future_planning", {})

    company_name = get_company_name(data)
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
    market_rank = market.get("industry_rank", "-")
    haier_coop = future.get("haier_cooperation_projects", "-")

    latest_round = equity.get("latest_round", "-")
    latest_valuation = equity.get("latest_valuation", "-")
    round_year = equity.get("round_year", "-")
    round_amount = equity.get("round_amount", "-")

    generated_at = datetime.now(timezone.utc).astimezone().isoformat(timespec="minutes")

    lines = [
        f"# {company_name} — OnePage 核心看板",
        "",
        f"> 生成时间：{generated_at}",
        "",
        "## 第一层：核心概览",
        "",
        "```",
        f"【企业基础】{company_name}（{credit_code}）| 成立 {founded} | {stage} | {track} 赛道",
        f"【核心财务】近 1 年营收 {revenue}（{_format_yoy(revenue_yoy)}）| 净利率 {_format_pct(net_margin)} | 资产负债率 {_format_pct(debt_ratio)} | 经营现金流 {cashflow}（{_format_yoy(cashflow_yoy)}）",
        f"【核心优势】赛道市占率 TOP{market_rank} | 核心专利 {patent_total} 项（发明占比 {_format_pct(invention_ratio)}）| {haier_coop}",
        f"【核心估值】最新估值 {latest_valuation} | 最新轮次 {latest_round}（{round_year} 年，融资金额 {round_amount}）",
        "```",
        "",
        "## 钻取链接",
        "",
    ]

    # 追加第二层卡片入口
    for card_key, card_label in [
        ("financial_health", "💰 财务健康"),
        ("equity_funding", "📊 股权投融资"),
        ("legal_compliance", "⚖️ 法务合规"),
        ("patent_tech", "💡 专利技术"),
        ("human_resources", "👥 人力资源"),
        ("market_operations", "📈 市场运营"),
        ("supply_chain", "🔗 交易供应链"),
        ("strategy_planning", "🎯 战略规划"),
    ]:
        lines.append(f"- [{card_label}](dimensions/{card_key}.md)")

    lines += [
        "",
        "## 深度明细",
        "",
    ]
    for dim_key, dim_label in DIMENSION_LABELS.items():
        lines.append(f"- [{dim_label}](details/{dim_key}_detail.md)")

    lines += [
        "",
        "## 风险/优势预警",
        "",
        "详见 [alerts.json](alerts.json)",
    ]

    return "\n".join(lines) + "\n"


# ── 第二层：8 维度卡片 ─────────────────────────────────────────

def generate_dimension_cards(
    data: dict[str, Any],
    config: dict[str, Any],
    output_dir: Path,
    project_status: str | None = None,
) -> list[str]:
    """生成第二层 8 张维度卡片（每张一个 MD 文件）。"""
    output_dir.mkdir(parents=True, exist_ok=True)
    dims = data.get("dimensions", {})
    cards = config.get("dimension_cards", {}).get("cards", [])

    # 按项目状态排序
    status_cfg = config.get("project_status_config", {})
    priority_cards: list[str] = []
    if project_status and project_status in status_cfg:
        priority_cards = status_cfg[project_status].get("priority_cards", [])

    generated: list[str] = []
    for card in cards:
        card_key = card["key"]
        card_label = card["label"]
        chart_type = card.get("chart_type", "")
        dim_key = CARD_DIM_MAP.get(card_key, card_key)
        dim_data = dims.get(dim_key, {})

        is_priority = card_key in priority_cards
        priority_marker = " ⭐️" if is_priority else ""

        lines = [
            f"# {card_label}{priority_marker}",
            "",
            f"> 可视化：{chart_type}  |  钻取至：[{card_label} 深度明细](../details/{dim_key}_detail.md)",
            "",
            "## 核心指标",
            "",
        ]

        if not dim_data:
            lines.append("*暂无数据，请上传相关资料。*")
        else:
            lines.append("| 指标 | 数值 |")
            lines.append("|------|------|")
            for ind in card.get("indicators", []):
                val = dim_data.get(ind, "-")
                if isinstance(val, (dict, list)):
                    val = f"（共 {len(val)} 条）"
                lines.append(f"| {ind} | {val} |")

        lines += [
            "",
            "## 图表",
            "",
            f"<!-- 插入图表：../charts/{card_key}.png -->",
            "",
            f"🔗 [查看 {card_label} 深度明细](../details/{dim_key}_detail.md)",
            "",
        ]

        file_path = output_dir / f"{card_key}.md"
        write_text("\n".join(lines), file_path)
        generated.append(str(file_path))

    return generated


# ── 第三层：10 维度深度明细 ─────────────────────────────────────

def generate_details(
    data: dict[str, Any],
    output_dir: Path,
) -> list[str]:
    """生成第三层深度明细（10 维度各一个 MD 文件）。"""
    output_dir.mkdir(parents=True, exist_ok=True)
    dims = data.get("dimensions", {})
    company_name = get_company_name(data)
    generated: list[str] = []

    for dim_key, dim_label in DIMENSION_LABELS.items():
        dim_data = dims.get(dim_key, {})
        lines = [
            f"# {dim_label} — {company_name} 深度明细",
            "",
            f"> 🔙 [返回 OnePage 看板](../overview.md)",
            "",
            "## 一、全量数据",
            "",
        ]

        if not dim_data:
            lines.append(f"*{dim_label} 暂无数据。*")
        else:
            for key, val in dim_data.items():
                if key.startswith("_"):
                    continue
                if isinstance(val, list):
                    lines += [f"### {key}", ""]
                    if val and isinstance(val[0], dict):
                        headers = list(val[0].keys())
                        lines.append("| " + " | ".join(headers) + " |")
                        lines.append("| " + " | ".join(["---"] * len(headers)) + " |")
                        for rec in val:
                            row = [str(rec.get(h, "-")) for h in headers]
                            lines.append("| " + " | ".join(row) + " |")
                    else:
                        for item in val:
                            lines.append(f"- {item}")
                    lines.append("")
                elif isinstance(val, dict):
                    lines += [f"### {key}", "", "| 字段 | 数值 |", "|------|------|"]
                    for k2, v2 in val.items():
                        lines.append(f"| {k2} | {v2} |")
                    lines.append("")
                else:
                    lines.append(f"- **{key}**: {val}")

        lines += [
            "",
            "## 二、数据来源",
            "",
            "| 字段 | 来源 | 获取时间 | 获取方式 |",
            "|------|------|---------|---------|",
        ]
        for src in data.get("data_sources", []):
            prov = src.get("provenance", {})
            lines.append(f"| - | {prov.get('source', '-')} | {prov.get('fetched_at', '-')} | {prov.get('via', '-')} |")

        lines += [
            "",
            "## 三、导出",
            "",
            f"- [下载 JSON]({dim_key}_raw.json)",
            "",
        ]

        file_path = output_dir / f"{dim_key}_detail.md"
        write_text("\n".join(lines), file_path)
        generated.append(str(file_path))

    return generated


# ── 项目状态适配视图 ────────────────────────────────────────────

def generate_state_view(
    data: dict[str, Any],
    config: dict[str, Any],
    status: str,
) -> str:
    """生成项目状态适配视图（MD）。"""
    status_cfg = config.get("project_status_config", {}).get(status, {})
    label = status_cfg.get("label", status)
    description = status_cfg.get("description", "")
    priority_cards = status_cfg.get("priority_cards", [])
    hidden_cards = status_cfg.get("hidden_cards", [])
    focus_dims = status_cfg.get("focus_dimensions", [])

    company_name = get_company_name(data)

    lines = [
        f"# {company_name} — {label} 视角看板",
        "",
        f"> **说明**：{description}",
        "",
        f"## 优先展示卡片",
        "",
    ]
    for c in priority_cards:
        lines.append(f"- ⭐️ [{c}](../dimensions/{c}.md)")

    if hidden_cards:
        lines += ["", "## 隐藏卡片", ""]
        for c in hidden_cards:
            lines.append(f"- ❌ {c}")

    lines += [
        "",
        "## 重点关注维度",
        "",
    ]
    for d in focus_dims:
        lines.append(f"- {d}")

    # 状态专属模块
    if status == "post_investment":
        lines += [
            "",
            "## 投后专项：对赌目标完成率",
            "",
            "| 对赌维度 | 目标 | 实际 | 完成率 | 状态 |",
            "|---------|------|------|--------|------|",
            "| 营收 | - | - | - | - |",
            "| 净利润 | - | - | - | - |",
            "",
            "## 投后专项：关键里程碑",
            "",
            "| 里程碑 | 计划时间 | 实际时间 | 状态 |",
            "|-------|---------|---------|------|",
            "| - | - | - | - |",
        ]
    elif status == "exit":
        lines += [
            "",
            "## 退出专项：估值变化",
            "",
            "<!-- 估值变化曲线图 -->",
            "",
            "## 退出专项：回报分析",
            "",
            "| 指标 | 数值 |",
            "|------|------|",
            "| 投资成本 | - |",
            "| 当前估值 | - |",
            "| MOIC | - |",
            "| 预估 IRR | - |",
            "",
            "## 退出专项：退出路径",
            "",
            "1. IPO（推荐度 🟢）：",
            "2. 并购（推荐度 🟡）：",
            "3. 老股转让（推荐度 🟢）：",
        ]

    return "\n".join(lines) + "\n"


# ── 红黄绿预警 ─────────────────────────────────────────────────

def generate_alerts_json(
    data: dict[str, Any],
    config: dict[str, Any],
) -> dict[str, Any]:
    """调用 risk_scorer 逻辑生成 alerts.json。"""
    result = score_risks(data, config)
    return {
        "meta": result["meta"],
        "overall": result["overall"],
        "alerts": result["warnings"],
    }


# ── 图表生成 ───────────────────────────────────────────────────

def generate_financial_trend(data: dict[str, Any], output_path: Path) -> None:
    """生成财务趋势图。"""
    plt = init_matplotlib()
    if plt is None:
        return

    financial = data.get("dimensions", {}).get("financial_data", {})
    time_series = financial.get("time_series", [])
    if not time_series:
        print("⚠️ 无财务时序数据，跳过趋势图")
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
    plt.title(f"{get_company_name(data)} 营收与利润趋势", fontsize=16, fontweight="bold")
    plt.tight_layout()
    plt.savefig(str(output_path), dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  📊 财务趋势图：{output_path}")


def generate_equity_pie(data: dict[str, Any], output_path: Path) -> None:
    """生成股权结构饼图。"""
    plt = init_matplotlib()
    if plt is None:
        return

    equity = data.get("dimensions", {}).get("equity_funding", {})
    shareholders = equity.get("shareholders", [])
    if not shareholders:
        print("⚠️ 无股权数据，跳过饼图")
        return

    sorted_sh = sorted(shareholders, key=lambda x: x.get("share_ratio", 0), reverse=True)
    top5 = sorted_sh[:5]
    other_ratio = sum(s.get("share_ratio", 0) for s in sorted_sh[5:])

    labels = [s.get("shareholder_name", "未知") for s in top5]
    sizes = [s.get("share_ratio", 0) for s in top5]
    if other_ratio > 0:
        labels.append("其他")
        sizes.append(other_ratio)

    colors = ["#1E2761", "#2563eb", "#7c3aed", "#059669", "#f59e0b", "#94a3b8"]

    fig, ax = plt.subplots(figsize=(10, 10))
    ax.pie(sizes, labels=labels, autopct="%1.1f%%", colors=colors[:len(labels)],
           startangle=90, textprops={"fontsize": 11})
    ax.set_title(f"{get_company_name(data)} 股权结构", fontsize=16, fontweight="bold")
    plt.tight_layout()
    plt.savefig(str(output_path), dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  📊 股权结构饼图：{output_path}")


def generate_patent_trend(data: dict[str, Any], output_path: Path) -> None:
    """生成专利申请趋势柱状图。"""
    plt = init_matplotlib()
    if plt is None:
        return

    patent = data.get("dimensions", {}).get("patent_tech", {})
    patents = patent.get("patent_list", [])
    if not patents:
        return

    from collections import Counter
    years: list[str] = []
    for p in patents:
        date_str = p.get("application_date", "")
        if date_str:
            year = str(date_str)[:4]
            years.append(year)

    if not years:
        return

    counter = Counter(years)
    sorted_years = sorted(counter.keys())
    counts = [counter[y] for y in sorted_years]

    fig, ax = plt.subplots(figsize=(12, 6))
    ax.bar(sorted_years, counts, color="#059669", alpha=0.8)
    ax.set_xlabel("年份", fontsize=12)
    ax.set_ylabel("专利数量", fontsize=12)
    ax.set_title(f"{get_company_name(data)} 专利申请趋势", fontsize=16, fontweight="bold")
    plt.tight_layout()
    plt.savefig(str(output_path), dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  📊 专利趋势图：{output_path}")


def generate_hr_structure(data: dict[str, Any], output_path: Path) -> None:
    """生成岗位结构饼图。"""
    plt = init_matplotlib()
    if plt is None:
        return

    hr = data.get("dimensions", {}).get("human_resources", {})
    ratios = {
        "研发": hr.get("rd_ratio", 0),
        "销售": hr.get("sales_ratio", 0),
        "生产": hr.get("production_ratio", 0),
        "管理": hr.get("mgmt_ratio", 0),
    }
    # 过滤 0 值
    ratios = {k: v for k, v in ratios.items() if v > 0}
    if not ratios:
        return

    fig, ax = plt.subplots(figsize=(8, 8))
    ax.pie(ratios.values(), labels=ratios.keys(), autopct="%1.1f%%",
           colors=["#8b5cf6", "#2563eb", "#f59e0b", "#059669"], startangle=90)
    ax.set_title(f"{get_company_name(data)} 岗位结构", fontsize=16, fontweight="bold")
    plt.tight_layout()
    plt.savefig(str(output_path), dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  📊 岗位结构饼图：{output_path}")


# ── CLI ────────────────────────────────────────────────────────

def cmd_overview(args: argparse.Namespace) -> None:
    data = load_json(args.data)
    content = generate_overview(data)
    write_text(content, args.output)
    print(f"✅ 核心概览：{args.output}")


def cmd_dimensions(args: argparse.Namespace) -> None:
    data = load_json(args.data)
    config = load_json(args.config)
    output_dir = Path(args.output)
    status = getattr(args, "status", None)
    files = generate_dimension_cards(data, config, output_dir, status)
    print(f"✅ {len(files)} 张维度卡片已生成：{output_dir}")


def cmd_details(args: argparse.Namespace) -> None:
    data = load_json(args.data)
    output_dir = Path(args.output)
    files = generate_details(data, output_dir)
    print(f"✅ {len(files)} 份深度明细已生成：{output_dir}")


def cmd_state_view(args: argparse.Namespace) -> None:
    data = load_json(args.data)
    config = load_json(args.config)
    content = generate_state_view(data, config, args.status)
    write_text(content, args.output)
    print(f"✅ {args.status} 视角看板：{args.output}")


def cmd_alerts(args: argparse.Namespace) -> None:
    data = load_json(args.data)
    config = load_json(args.config)
    alerts = generate_alerts_json(data, config)
    output_path = Path(args.output)
    write_json(alerts, output_path)
    overall = alerts["overall"]
    print(f"✅ 预警 JSON：{output_path}")
    print(f"   🔴 {overall['red_count']} | 🟡 {overall['yellow_count']} | 🟢 {overall['green_count']}")


def cmd_charts(args: argparse.Namespace) -> None:
    data = load_json(args.data)
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    generate_financial_trend(data, output_dir / "financial_trend.png")
    generate_equity_pie(data, output_dir / "equity_pie.png")
    generate_patent_trend(data, output_dir / "patent_trend.png")
    generate_hr_structure(data, output_dir / "staff_structure.png")
    print(f"✅ 图表生成完成 → {output_dir}")


def cmd_full(args: argparse.Namespace) -> None:
    """一键生成完整看板。"""
    data = load_json(args.data)
    config = load_json(args.config)
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. overview
    write_text(generate_overview(data), output_dir / "overview.md")
    # 2. 8 维度卡片
    generate_dimension_cards(data, config, output_dir / "dimensions", getattr(args, "status", None))
    # 3. 10 维度明细
    generate_details(data, output_dir / "details")
    # 4. 图表
    charts_dir = output_dir / "charts"
    charts_dir.mkdir(exist_ok=True)
    generate_financial_trend(data, charts_dir / "financial_trend.png")
    generate_equity_pie(data, charts_dir / "equity_pie.png")
    generate_patent_trend(data, charts_dir / "patent_trend.png")
    generate_hr_structure(data, charts_dir / "staff_structure.png")
    # 5. 预警
    write_json(generate_alerts_json(data, config), output_dir / "alerts.json")
    # 6. 4 种状态视图
    state_views_dir = output_dir / "state_views"
    state_views_dir.mkdir(exist_ok=True)
    for status in ["reserve", "pre_investment", "post_investment", "exit"]:
        write_text(generate_state_view(data, config, status), state_views_dir / f"{status}.md")

    print(f"✅ 完整 OnePage 看板已生成 → {output_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description="OnePage 核心看板生成工具")
    sub = parser.add_subparsers(dest="command")

    p_ov = sub.add_parser("overview", help="第一层核心概览")
    p_ov.add_argument("--data", required=True)
    p_ov.add_argument("--output", required=True)
    p_ov.set_defaults(func=cmd_overview)

    p_dim = sub.add_parser("dimensions", help="第二层 8 维度卡片")
    p_dim.add_argument("--data", required=True)
    p_dim.add_argument("--config", required=True)
    p_dim.add_argument("--status", default=None)
    p_dim.add_argument("--output", required=True)
    p_dim.set_defaults(func=cmd_dimensions)

    p_det = sub.add_parser("details", help="第三层 10 维度深度明细")
    p_det.add_argument("--data", required=True)
    p_det.add_argument("--output", required=True)
    p_det.set_defaults(func=cmd_details)

    p_sv = sub.add_parser("state-view", help="项目状态适配视图")
    p_sv.add_argument("--data", required=True)
    p_sv.add_argument("--config", required=True)
    p_sv.add_argument("--status", required=True, choices=["reserve", "pre_investment", "post_investment", "exit"])
    p_sv.add_argument("--output", required=True)
    p_sv.set_defaults(func=cmd_state_view)

    p_al = sub.add_parser("alerts", help="红黄绿预警 JSON")
    p_al.add_argument("--data", required=True)
    p_al.add_argument("--config", required=True)
    p_al.add_argument("--output", required=True)
    p_al.set_defaults(func=cmd_alerts)

    p_ch = sub.add_parser("charts", help="可视化图表")
    p_ch.add_argument("--data", required=True)
    p_ch.add_argument("--output", required=True)
    p_ch.set_defaults(func=cmd_charts)

    p_fl = sub.add_parser("full", help="一键生成完整看板")
    p_fl.add_argument("--data", required=True)
    p_fl.add_argument("--config", required=True)
    p_fl.add_argument("--status", default=None)
    p_fl.add_argument("--output", required=True, help="输出目录")
    p_fl.set_defaults(func=cmd_full)

    args = parser.parse_args()
    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(1)
    args.func(args)


if __name__ == "__main__":
    main()
