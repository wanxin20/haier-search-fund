"""标准化企业运营分析报告生成工具。

基于企业全维度数据，自动生成标准化、结构化的企业初步运营分析报告，
报告控制在 10 页，支持 Word/PDF 导出。

使用方式：
    # 全维度分析
    python report_generator.py analyze --data company_data.json --output analysis_result.json

    # 生成运营分析报告
    python report_generator.py report --data analysis_result.json --template assets/analysis-report-template.md --output report.md

    # 导出 Word 格式
    python report_generator.py export --input report.md --format docx --output report.docx

    # 导出 PDF 格式
    python report_generator.py export --input report.md --format pdf --output report.pdf
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


# ── 报告章节常量 ──────────────────────────────────────────────────

REPORT_CHAPTERS: list[dict[str, str]] = [
    {"key": "company_profile", "label": "企业基础画像"},
    {"key": "overview", "label": "全维度核心数据概览"},
    {"key": "dimension_analysis", "label": "单维度深度分析"},
    {"key": "benchmark", "label": "行业对标分析"},
    {"key": "advantages", "label": "核心优势与投资亮点"},
    {"key": "risks", "label": "潜在风险与应对建议"},
    {"key": "conclusion", "label": "核心结论与投资参考"},
]


# ── 全维度分析 ──────────────────────────────────────────────────────

def analyze_company(
    data: dict[str, Any],
    benchmark_type: str = "track_average",
) -> dict[str, Any]:
    """对企业全维度数据执行分析，生成分析结果。"""
    dims = data.get("dimensions", {})
    company_name = data.get("company_name", "未知")

    result: dict[str, Any] = {
        "company_name": company_name,
        "analyzed_at": datetime.now(timezone.utc).isoformat(),
        "benchmark_type": benchmark_type,
        "chapters": {},
    }

    # 第1章：企业基础画像
    basic = dims.get("company_basic", {})
    advantages = _identify_advantages(dims)
    result["chapters"]["company_profile"] = {
        "basic_info": basic,
        "business_description": dims.get("product_business", {}).get("business_description", ""),
        "competitive_advantages": advantages,
    }

    # 第2章：全维度核心数据概览
    result["chapters"]["overview"] = {
        "core_indicators": _extract_core_indicators(dims),
        "alerts": _evaluate_alerts(dims),
    }

    # 第3章：单维度深度分析
    result["chapters"]["dimension_analysis"] = {
        "financial": _analyze_financial(dims.get("financial_data", {})),
        "equity": _analyze_equity(dims.get("equity_funding", {})),
        "legal": _analyze_legal(dims.get("legal_compliance", {})),
        "patent": _analyze_patent(dims.get("patent_tech", {})),
        "hr": _analyze_hr(dims.get("human_resources", {})),
        "market": dims.get("market_operations", {}),
        "supply_chain": dims.get("supply_chain", {}),
        "strategy": dims.get("future_planning", {}),
    }

    # 第4章：行业对标分析
    result["chapters"]["benchmark"] = {
        "benchmark_type": benchmark_type,
        "comparisons": _build_benchmark_comparisons(dims),
    }

    # 第5章：核心优势与投资亮点
    result["chapters"]["advantages"] = advantages

    # 第6章：潜在风险与应对建议
    result["chapters"]["risks"] = _identify_risks(dims)

    # 第7章：核心结论
    result["chapters"]["conclusion"] = {
        "overall_assessment": _generate_assessment(dims),
        "follow_up_items": _generate_follow_up(dims),
    }

    return result


def _extract_core_indicators(dims: dict[str, Any]) -> list[dict[str, Any]]:
    """提取核心指标汇总。"""
    indicators: list[dict[str, Any]] = []
    financial = dims.get("financial_data", {})
    patent = dims.get("patent_tech", {})
    hr = dims.get("human_resources", {})
    legal = dims.get("legal_compliance", {})
    equity = dims.get("equity_funding", {})

    indicator_map = [
        ("财务", "营业收入", financial.get("revenue"), financial.get("revenue_yoy")),
        ("财务", "归母净利润", financial.get("net_profit"), financial.get("profit_yoy")),
        ("财务", "毛利率", financial.get("gross_margin"), None),
        ("财务", "资产负债率", financial.get("debt_ratio"), None),
        ("财务", "经营活动现金流", financial.get("operating_cashflow"), financial.get("cashflow_yoy")),
        ("股权", "最新估值", equity.get("latest_valuation"), None),
        ("股权", "最新融资轮次", equity.get("latest_round"), None),
        ("专利", "专利总量", patent.get("patent_total"), patent.get("patent_yoy")),
        ("专利", "发明专利占比", patent.get("invention_ratio"), None),
        ("人力", "员工总人数", hr.get("total_employees"), hr.get("employee_yoy")),
        ("合规", "经营状态", legal.get("business_status"), None),
    ]

    for dim, name, value, yoy in indicator_map:
        if value is not None:
            indicators.append({
                "dimension": dim,
                "name": name,
                "value": value,
                "yoy": yoy,
            })

    return indicators


def _analyze_financial(financial: dict[str, Any]) -> dict[str, Any]:
    """分析财务维度。"""
    analysis: dict[str, Any] = {"raw": financial}

    # 趋势判断
    revenue_yoy = financial.get("revenue_yoy")
    if isinstance(revenue_yoy, (int, float)):
        if revenue_yoy >= 30:
            analysis["revenue_trend"] = "高速增长"
        elif revenue_yoy >= 10:
            analysis["revenue_trend"] = "稳健增长"
        elif revenue_yoy >= 0:
            analysis["revenue_trend"] = "低速增长"
        else:
            analysis["revenue_trend"] = "营收下滑"

    debt_ratio = financial.get("debt_ratio")
    if isinstance(debt_ratio, (int, float)):
        if debt_ratio < 30:
            analysis["debt_assessment"] = "负债率较低，财务安全"
        elif debt_ratio < 50:
            analysis["debt_assessment"] = "负债率适中，财务健康"
        elif debt_ratio < 70:
            analysis["debt_assessment"] = "负债率偏高，需关注"
        else:
            analysis["debt_assessment"] = "负债率过高，存在风险"

    return analysis


def _analyze_equity(equity: dict[str, Any]) -> dict[str, Any]:
    """分析股权与投融资维度。"""
    analysis: dict[str, Any] = {"raw": equity}

    shareholders = equity.get("shareholders", [])
    if shareholders:
        top1 = max(shareholders, key=lambda x: x.get("share_ratio", 0), default={})
        analysis["controller"] = top1.get("shareholder_name", "未知")
        analysis["top1_ratio"] = top1.get("share_ratio", 0)
        # 股权集中度
        total_top3 = sum(
            s.get("share_ratio", 0)
            for s in sorted(shareholders, key=lambda x: x.get("share_ratio", 0), reverse=True)[:3]
        )
        analysis["top3_concentration"] = round(total_top3, 1)

    has_pledge = any(
        s.get("pledge_status", "无质押") != "无质押"
        for s in shareholders
    )
    analysis["has_equity_pledge"] = has_pledge

    return analysis


def _analyze_legal(legal: dict[str, Any]) -> dict[str, Any]:
    """分析法务合规维度。"""
    return {
        "raw": legal,
        "business_status": legal.get("business_status", "未知"),
        "litigation_count": len(legal.get("litigation", [])),
        "penalty_count": len(legal.get("penalty", [])),
    }


def _analyze_patent(patent: dict[str, Any]) -> dict[str, Any]:
    """分析专利与技术维度。"""
    analysis: dict[str, Any] = {"raw": patent}
    invention_ratio = patent.get("invention_ratio")
    if isinstance(invention_ratio, (int, float)):
        if invention_ratio >= 60:
            analysis["tech_barrier"] = "技术壁垒强"
        elif invention_ratio >= 40:
            analysis["tech_barrier"] = "技术壁垒中等"
        else:
            analysis["tech_barrier"] = "技术壁垒较弱"
    return analysis


def _analyze_hr(hr: dict[str, Any]) -> dict[str, Any]:
    """分析人力资源维度。"""
    return {
        "raw": hr,
        "total_employees": hr.get("total_employees"),
        "rd_ratio": hr.get("rd_ratio"),
        "turnover_rate": hr.get("turnover_rate"),
    }


def _evaluate_alerts(dims: dict[str, Any]) -> list[dict[str, str]]:
    """评估风险/优势预警。level 使用 risk_high/risk_medium/advantage 与看板模块保持一致。"""
    alerts: list[dict[str, str]] = []
    financial = dims.get("financial_data", {})

    debt = financial.get("debt_ratio")
    if isinstance(debt, (int, float)) and debt >= 70:
        alerts.append({"level": "risk_high", "dimension": "财务", "msg": "高负债风险"})
    elif isinstance(debt, (int, float)) and debt >= 50:
        alerts.append({"level": "risk_medium", "dimension": "财务", "msg": "负债率偏高"})

    cashflow = financial.get("operating_cashflow")
    if isinstance(cashflow, (int, float)) and cashflow < 0:
        alerts.append({"level": "risk_high", "dimension": "财务", "msg": "经营现金流为负"})

    revenue_yoy = financial.get("revenue_yoy")
    if isinstance(revenue_yoy, (int, float)) and revenue_yoy >= 30:
        alerts.append({"level": "advantage", "dimension": "财务", "msg": "高速成长"})

    patent = dims.get("patent_tech", {})
    inv_ratio = patent.get("invention_ratio")
    if isinstance(inv_ratio, (int, float)) and inv_ratio >= 60:
        alerts.append({"level": "advantage", "dimension": "专利", "msg": "技术壁垒强"})

    return alerts


def _identify_advantages(dims: dict[str, Any]) -> list[dict[str, str]]:
    """识别核心优势。"""
    advantages: list[dict[str, str]] = []
    financial = dims.get("financial_data", {})
    patent = dims.get("patent_tech", {})
    market = dims.get("market_operations", {})

    if isinstance(financial.get("revenue_yoy"), (int, float)) and financial["revenue_yoy"] >= 30:
        advantages.append({"type": "成长优势", "desc": f"营收增速{financial['revenue_yoy']}%，高速成长"})

    if isinstance(patent.get("invention_ratio"), (int, float)) and patent["invention_ratio"] >= 60:
        advantages.append({"type": "技术优势", "desc": f"发明专利占比{patent['invention_ratio']}%，技术壁垒强"})

    if isinstance(market.get("market_rank"), (int, float)) and market["market_rank"] <= 3:
        advantages.append({"type": "市场优势", "desc": f"赛道排名第{market['market_rank']}，行业领先"})

    return advantages


def _identify_risks(dims: dict[str, Any]) -> list[dict[str, str]]:
    """识别潜在风险（覆盖财务、法务、股权、供应链、人力等多维度）。"""
    risks: list[dict[str, str]] = []
    financial = dims.get("financial_data", {})
    legal = dims.get("legal_compliance", {})
    equity = dims.get("equity_funding", {})
    supply = dims.get("supply_chain", {})
    hr = dims.get("human_resources", {})
    market = dims.get("market_operations", {})

    # ── 财务维度 ──
    debt = financial.get("debt_ratio")
    if isinstance(debt, (int, float)) and debt >= 50:
        level = "高" if debt >= 70 else "中"
        risks.append({"dimension": "财务", "desc": f"资产负债率{debt}%", "level": level, "mitigation": "关注偿债能力和融资安排"})

    cashflow = financial.get("operating_cashflow")
    if isinstance(cashflow, (int, float)) and cashflow < 0:
        risks.append({"dimension": "财务", "desc": "经营活动现金流为负", "level": "高", "mitigation": "分析现金流恶化原因，关注短期偿债压力"})

    revenue_yoy = financial.get("revenue_yoy")
    if isinstance(revenue_yoy, (int, float)) and revenue_yoy < 0:
        level = "高" if revenue_yoy < -20 else "中"
        risks.append({"dimension": "财务", "desc": f"营收同比下滑{revenue_yoy}%", "level": level, "mitigation": "分析营收下滑原因，关注市场竞争和客户流失"})

    # ── 法务维度 ──
    if legal.get("litigation"):
        risks.append({"dimension": "法务", "desc": f"存在{len(legal['litigation'])}条涉诉记录", "level": "中", "mitigation": "核实涉诉详情和潜在影响"})

    if legal.get("penalty"):
        risks.append({"dimension": "法务", "desc": f"存在{len(legal['penalty'])}条行政处罚记录", "level": "中", "mitigation": "确认整改情况和后续影响"})

    # ── 股权维度 ──
    shareholders = equity.get("shareholders", [])
    has_pledge = False
    has_freeze = False
    for s in shareholders:
        if s.get("pledge_status", "无质押") != "无质押":
            has_pledge = True
        if s.get("freeze_status", "无冻结") != "无冻结":
            has_freeze = True
        if has_pledge and has_freeze:
            break

    if has_pledge:
        risks.append({"dimension": "股权", "desc": "存在股权质押情况", "level": "中", "mitigation": "核实质押比例、质押方及解押计划"})
    if has_freeze:
        risks.append({"dimension": "股权", "desc": "存在股权冻结情况", "level": "高", "mitigation": "核实冻结原因、涉及纠纷及解冻预期"})

    # ── 供应链维度 ──
    capacity = supply.get("capacity_utilization")
    if isinstance(capacity, (int, float)) and capacity < 50:
        risks.append({"dimension": "供应链", "desc": f"产能利用率仅{capacity}%", "level": "中", "mitigation": "分析产能闲置原因，关注订单充足度"})

    collection_rate = supply.get("collection_rate")
    if isinstance(collection_rate, (int, float)) and collection_rate < 70:
        risks.append({"dimension": "供应链", "desc": f"回款率仅{collection_rate}%", "level": "中", "mitigation": "关注应收账款质量和客户信用状况"})

    # ── 人力维度 ──
    turnover = hr.get("turnover_rate")
    if isinstance(turnover, (int, float)) and turnover >= 20:
        level = "高" if turnover >= 30 else "中"
        risks.append({"dimension": "人力", "desc": f"员工流失率{turnover}%", "level": level, "mitigation": "关注核心团队稳定性和人才激励机制"})

    # ── 市场维度 ──
    top_customer = market.get("top_customer_ratio")
    if isinstance(top_customer, (int, float)) and top_customer >= 50:
        risks.append({"dimension": "市场", "desc": f"前3大客户占比{top_customer}%，客户集中度高", "level": "中", "mitigation": "关注客户依赖风险和新客户拓展能力"})

    top_supplier = market.get("top_supplier_ratio")
    if isinstance(top_supplier, (int, float)) and top_supplier >= 50:
        risks.append({"dimension": "市场", "desc": f"前3大供应商占比{top_supplier}%，供应商集中度高", "level": "中", "mitigation": "关注供应链安全和备选供应商储备"})

    return risks


def _build_benchmark_comparisons(dims: dict[str, Any]) -> list[dict[str, Any]]:
    """构建行业对标数据（预留，实际对标需外部数据支持）。"""
    comparisons: list[dict[str, Any]] = []
    financial = dims.get("financial_data", {})

    benchmark_indicators = [
        ("营业收入", financial.get("revenue")),
        ("营收增速", financial.get("revenue_yoy")),
        ("毛利率", financial.get("gross_margin")),
        ("研发投入占比", financial.get("rd_expense_ratio")),
    ]

    for name, value in benchmark_indicators:
        if value is not None:
            comparisons.append({
                "indicator": name,
                "company_value": value,
                "track_average": None,  # 需外部数据填充
                "track_top3": None,
                "assessment": "待对标",
            })

    return comparisons


def _generate_assessment(dims: dict[str, Any]) -> str:
    """生成整体运营状态评估（文本）。"""
    parts: list[str] = []
    financial = dims.get("financial_data", {})

    revenue_yoy = financial.get("revenue_yoy")
    if isinstance(revenue_yoy, (int, float)):
        if revenue_yoy >= 30:
            parts.append("企业处于高速成长阶段，营收增速表现优异")
        elif revenue_yoy >= 10:
            parts.append("企业营收保持稳健增长态势")
        elif revenue_yoy >= 0:
            parts.append("企业营收增速放缓，需关注增长动力")
        else:
            parts.append("企业营收出现下滑，经营面临挑战")

    debt = financial.get("debt_ratio")
    if isinstance(debt, (int, float)):
        if debt < 50:
            parts.append("财务结构健康")
        elif debt < 70:
            parts.append("负债率偏高但尚在可控范围")
        else:
            parts.append("负债率较高，需重点关注偿债风险")

    return "。".join(parts) + "。" if parts else "数据不足，暂无法做出整体评估。"


def _generate_follow_up(dims: dict[str, Any]) -> list[dict[str, str]]:
    """生成后续跟踪重点。"""
    items: list[dict[str, str]] = []
    financial = dims.get("financial_data", {})

    if financial.get("debt_ratio") and financial["debt_ratio"] >= 50:
        items.append({"item": "跟踪负债率变化及偿债安排", "importance": "高"})
    if financial.get("operating_cashflow") and financial["operating_cashflow"] < 0:
        items.append({"item": "关注经营现金流改善情况", "importance": "高"})

    items.append({"item": "定期更新财务数据", "importance": "中"})
    items.append({"item": "跟踪行业竞争格局变化", "importance": "中"})

    return items


# ── 报告生成 ──────────────────────────────────────────────────────

def generate_report(
    analysis: dict[str, Any],
    template_path: str | None = None,
) -> str:
    """基于分析结果生成标准化报告（Markdown 格式）。"""
    company_name = analysis.get("company_name", "未知")
    chapters = analysis.get("chapters", {})

    lines: list[str] = [
        f"# {company_name} 企业运营分析报告\n",
        f"> 报告日期：{datetime.now().strftime('%Y-%m-%d')} | 项目状态：投前分析\n",
        "---\n",
    ]

    # 第1章：企业基础画像
    profile = chapters.get("company_profile", {})
    basic = profile.get("basic_info", {})
    lines.extend([
        "## 第1章：企业基础画像\n",
        "### 1.1 基本信息\n",
        "| 项目 | 内容 |",
        "|------|------|",
    ])
    basic_fields = [
        ("企业名称", basic.get("company_name", company_name)),
        ("统一社会信用代码", basic.get("credit_code", "-")),
        ("成立时间", basic.get("founded_date", "-")),
        ("企业性质", basic.get("company_type", "-")),
        ("注册资本", basic.get("registered_capital", "-")),
        ("所属赛道", basic.get("track_name", "-")),
        ("发展阶段", basic.get("development_stage", "-")),
    ]
    for label, val in basic_fields:
        lines.append(f"| {label} | {val} |")
    lines.append("")

    if profile.get("competitive_advantages"):
        lines.extend(["### 1.2 核心竞争优势\n"])
        for adv in profile["competitive_advantages"]:
            lines.append(f"- **{adv.get('type', '')}**: {adv.get('desc', '')}")
        lines.append("")

    # 第2章：全维度核心数据概览
    overview = chapters.get("overview", {})
    indicators = overview.get("core_indicators", [])
    lines.extend([
        "---\n",
        "## 第2章：全维度核心数据概览\n",
        "### 2.1 核心指标汇总\n",
        "| 维度 | 核心指标 | 当前值 | 同比变化 |",
        "|------|---------|--------|---------|",
    ])
    for ind in indicators:
        yoy = f"{ind['yoy']}%" if ind.get("yoy") is not None else "-"
        lines.append(f"| {ind['dimension']} | {ind['name']} | {ind['value']} | {yoy} |")
    lines.append("")

    alerts = overview.get("alerts", [])
    if alerts:
        lines.extend(["### 2.2 风险/优势预警\n"])
        for alert in alerts:
            icon = {"risk_high": "🔴", "risk_medium": "🟡", "advantage": "🟢"}.get(alert["level"], "⚪")
            lines.append(f"- {icon} [{alert['dimension']}] {alert['msg']}")
        lines.append("")

    # 第3章：单维度深度分析
    dim_analysis = chapters.get("dimension_analysis", {})
    lines.extend(["---\n", "## 第3章：单维度深度分析\n"])

    # 财务分析
    fin = dim_analysis.get("financial", {})
    if fin:
        lines.extend(["### 3.1 财务分析\n"])
        if fin.get("revenue_trend"):
            lines.append(f"**营收趋势**: {fin['revenue_trend']}\n")
        if fin.get("debt_assessment"):
            lines.append(f"**偿债能力**: {fin['debt_assessment']}\n")

    # 股权分析
    eq = dim_analysis.get("equity", {})
    if eq:
        lines.extend(["### 3.2 股权与投融资分析\n"])
        if eq.get("controller"):
            lines.append(f"**实控人**: {eq['controller']}（持股{eq.get('top1_ratio', '-')}%）\n")
        if eq.get("top3_concentration"):
            lines.append(f"**前3大股东集中度**: {eq['top3_concentration']}%\n")
        if eq.get("has_equity_pledge"):
            lines.append("**⚠️ 存在股权质押情况**\n")

    # 法务分析
    leg = dim_analysis.get("legal", {})
    if leg:
        lines.extend(["### 3.3 法务合规分析\n"])
        lines.append(f"**经营状态**: {leg.get('business_status', '-')}\n")
        lines.append(f"**涉诉记录**: {leg.get('litigation_count', 0)} 条\n")
        lines.append(f"**行政处罚**: {leg.get('penalty_count', 0)} 条\n")

    # 专利分析
    pat = dim_analysis.get("patent", {})
    if pat:
        lines.extend(["### 3.4 专利与技术分析\n"])
        if pat.get("tech_barrier"):
            lines.append(f"**技术壁垒评估**: {pat['tech_barrier']}\n")

    # 第4章：行业对标
    benchmark = chapters.get("benchmark", {})
    comparisons = benchmark.get("comparisons", [])
    if comparisons:
        lines.extend([
            "---\n",
            "## 第4章：行业对标分析\n",
            f"**对标类型**: {benchmark.get('benchmark_type', '赛道均值')}\n",
            "| 指标 | 企业值 | 赛道均值 | 赛道TOP3 | 定位 |",
            "|------|--------|---------|---------|------|",
        ])
        for comp in comparisons:
            lines.append(
                f"| {comp['indicator']} | {comp['company_value']} | "
                f"{comp.get('track_average', '-')} | {comp.get('track_top3', '-')} | "
                f"{comp.get('assessment', '-')} |"
            )
        lines.append("")

    # 第5章：核心优势
    advantages = chapters.get("advantages", [])
    if advantages:
        lines.extend(["---\n", "## 第5章：核心优势与投资亮点\n"])
        for i, adv in enumerate(advantages, 1):
            lines.append(f"{i}. **{adv.get('type', '')}**: {adv.get('desc', '')}")
        lines.append("")

    # 第6章：潜在风险
    risks = chapters.get("risks", [])
    if risks:
        lines.extend([
            "---\n",
            "## 第6章：潜在风险与应对建议\n",
            "| 风险维度 | 风险描述 | 风险等级 | 应对建议 |",
            "|----------|---------|---------|---------|",
        ])
        for risk in risks:
            lines.append(
                f"| {risk.get('dimension', '-')} | {risk.get('desc', '-')} | "
                f"{risk.get('level', '-')} | {risk.get('mitigation', '-')} |"
            )
        lines.append("")

    # 第7章：核心结论
    conclusion = chapters.get("conclusion", {})
    lines.extend(["---\n", "## 第7章：核心结论与投资参考\n"])
    if conclusion.get("overall_assessment"):
        lines.extend(["### 7.1 整体评估\n", f"{conclusion['overall_assessment']}\n"])

    follow_up = conclusion.get("follow_up_items", [])
    if follow_up:
        lines.extend([
            "### 7.2 后续跟踪重点\n",
            "| 序号 | 跟踪事项 | 重要性 |",
            "|------|---------|--------|",
        ])
        for i, item in enumerate(follow_up, 1):
            lines.append(f"| {i} | {item['item']} | {item['importance']} |")
        lines.append("")

    # 报告尾部
    lines.extend([
        "---\n",
        f"> **报告生成时间：** {analysis.get('analyzed_at', '-')}",
        "> **免责声明：** 本报告基于内部数据与公开信息生成，仅供内部投研参考，不构成投资建议。",
    ])

    return "\n".join(lines)


# ── 导出功能 ──────────────────────────────────────────────────────

def export_to_docx(markdown_content: str, output_path: str) -> None:
    """将 Markdown 报告导出为 Word 文档。"""
    try:
        from docx import Document
        from docx.shared import Pt, Inches
        from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
    except ImportError:
        print("❌ python-docx 未安装，请执行: pip install python-docx")
        sys.exit(1)

    doc = Document()

    # 设置默认字体
    style = doc.styles["Normal"]
    font = style.font
    font.name = "宋体"
    font.size = Pt(11)

    for line in markdown_content.split("\n"):
        stripped = line.strip()
        if not stripped:
            continue

        # 标题解析
        if stripped.startswith("# ") and not stripped.startswith("## "):
            p = doc.add_heading(stripped[2:], level=1)
            p.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER
        elif stripped.startswith("## "):
            doc.add_heading(stripped[3:], level=2)
        elif stripped.startswith("### "):
            doc.add_heading(stripped[4:], level=3)
        elif stripped.startswith("> "):
            p = doc.add_paragraph(stripped[2:])
            p.style = "Quote" if "Quote" in [s.name for s in doc.styles] else "Normal"
        elif stripped.startswith("- "):
            doc.add_paragraph(stripped[2:], style="List Bullet")
        elif stripped.startswith("| ") and "---" not in stripped:
            # 简单处理表格行：作为普通段落
            cells = [c.strip() for c in stripped.split("|")[1:-1]]
            doc.add_paragraph("  |  ".join(cells))
        elif stripped == "---":
            doc.add_page_break()
        elif stripped.startswith("**") and stripped.endswith("**"):
            p = doc.add_paragraph()
            run = p.add_run(stripped.strip("*"))
            run.bold = True
        else:
            doc.add_paragraph(stripped)

    doc.save(output_path)
    print(f"✅ Word 文档已导出: {output_path}")


def export_to_pdf(markdown_content: str, output_path: str) -> None:
    """将 Markdown 报告导出为 PDF（需要 weasyprint 或 markdown2）。"""
    try:
        import markdown
        from weasyprint import HTML
    except ImportError:
        print("❌ PDF 导出需要安装: pip install markdown weasyprint")
        print("   或者先导出为 Word，再用 Word 转 PDF")
        sys.exit(1)

    html_content = markdown.markdown(
        markdown_content,
        extensions=["tables", "fenced_code"],
    )
    styled_html = f"""
    <html>
    <head><meta charset="utf-8">
    <style>
        body {{ font-family: SimHei, sans-serif; font-size: 11pt; margin: 2cm; }}
        h1 {{ text-align: center; font-size: 18pt; }}
        h2 {{ font-size: 14pt; border-bottom: 1px solid #333; padding-bottom: 4px; }}
        h3 {{ font-size: 12pt; }}
        table {{ border-collapse: collapse; width: 100%; margin: 10px 0; }}
        th, td {{ border: 1px solid #ddd; padding: 6px 8px; text-align: left; font-size: 10pt; }}
        th {{ background-color: #f5f5f5; }}
        blockquote {{ color: #666; border-left: 3px solid #ccc; padding-left: 10px; }}
    </style>
    </head>
    <body>{html_content}</body>
    </html>
    """

    HTML(string=styled_html).write_pdf(output_path)
    print(f"✅ PDF 文档已导出: {output_path}")


# ── CLI 入口 ──────────────────────────────────────────────────────

def _load_json(path: str) -> dict[str, Any]:
    """加载 JSON 文件。"""
    p = Path(path)
    if not p.exists():
        print(f"❌ 文件不存在: {path}")
        sys.exit(1)
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def cmd_analyze(args: argparse.Namespace) -> None:
    """执行全维度分析。"""
    data = _load_json(args.data)
    benchmark = getattr(args, "benchmark", "track_average")
    result = analyze_company(data, benchmark)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"✅ 全维度分析完成 → {output_path}")


def cmd_report(args: argparse.Namespace) -> None:
    """生成运营分析报告。"""
    data = _load_json(args.data)
    template = getattr(args, "template", None)
    report = generate_report(data, template)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(report)

    print(f"✅ 运营分析报告已生成: {output_path}")


def cmd_export(args: argparse.Namespace) -> None:
    """导出报告（Word/PDF）。"""
    input_path = Path(args.input)
    if not input_path.exists():
        print(f"❌ 文件不存在: {args.input}")
        sys.exit(1)

    with open(input_path, encoding="utf-8") as f:
        content = f.read()

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if args.format == "docx":
        export_to_docx(content, str(output_path))
    elif args.format == "pdf":
        export_to_pdf(content, str(output_path))
    else:
        print(f"❌ 不支持的导出格式: {args.format}（支持: docx, pdf）")
        sys.exit(1)


def main() -> None:
    """命令行入口。"""
    parser = argparse.ArgumentParser(description="标准化企业运营分析报告生成工具")
    subparsers = parser.add_subparsers(dest="command", help="生成命令")

    # analyze
    p_analyze = subparsers.add_parser("analyze", help="全维度分析")
    p_analyze.add_argument("--data", required=True, help="企业数据 JSON")
    p_analyze.add_argument("--benchmark", default="track_average", help="对标类型: track_average/track_top3/same_round")
    p_analyze.add_argument("--output", required=True, help="输出分析结果路径")
    p_analyze.set_defaults(func=cmd_analyze)

    # report
    p_report = subparsers.add_parser("report", help="生成运营分析报告")
    p_report.add_argument("--data", required=True, help="分析结果 JSON")
    p_report.add_argument("--template", default=None, help="报告模板路径")
    p_report.add_argument("--output", required=True, help="输出报告路径")
    p_report.set_defaults(func=cmd_report)

    # export
    p_export = subparsers.add_parser("export", help="导出报告")
    p_export.add_argument("--input", required=True, help="Markdown 报告路径")
    p_export.add_argument("--format", required=True, choices=["docx", "pdf"], help="导出格式")
    p_export.add_argument("--output", required=True, help="输出文件路径")
    p_export.set_defaults(func=cmd_export)

    args = parser.parse_args()
    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(1)
    args.func(args)


if __name__ == "__main__":
    main()
