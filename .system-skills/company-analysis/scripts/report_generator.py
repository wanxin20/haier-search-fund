"""投资决策汇报报告生成工具（按 PPT 模板 61854 结构：6 章 + 2 附录）。

支持：
- 单维度深度分析（10 维度）
- 多维度交叉分析
- 行业对标分析（赛道均值/TOP3/同轮次/自定义）
- 投资决策汇报报告生成（Markdown，6 章 + 2 附录）

**Word / PDF / PPT 导出不在本脚本范围**：
- MD → Word：调用 `docx` skill（或 `pandoc report.md -o report.docx`）
- MD → PDF ：调用 `pdf` skill（或 `pandoc report.md -o report.pdf`）
- MD → PPT ：调用 `pptx` skill + 本目录 `ppt_generator.py prepare` 生成的文本替换映射

使用方式：
    python report_generator.py analyze-single --data data/unified_dataset.json \
        --dim financial_data --output analysis/single_dimension/financial.json

    python report_generator.py analyze-cross --data ... \
        --combos "financial_data×equity_funding,patent_tech×human_resources" \
        --output analysis/cross_dimension.json

    python report_generator.py benchmark --data ... --benchmark-type track_average \
        --target-dims "financial,patent,hr,market" --output analysis/benchmark.json

    python report_generator.py report --data ... --benchmark analysis/benchmark.json \
        --risk analysis/risk_warnings.json --user-inputs user_inputs.json \
        --output output/{企业}_投资决策汇报_{YYYYMMDD}.md
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent))
from _common import DIMENSION_LABELS, get_company_name, load_json, write_json, write_text  # noqa: E402

PPT_CHAPTERS = [
    {"key": "why_buy", "label": "一、为什么买", "slide": 3},
    {"key": "what_buy", "label": "二、买什么", "slide": 4,
     "subs": ["标的基本信息", "标的业务分析", "标的核心能力", "标的财务分析", "标的法律分析", "尽调核心结论"]},
    {"key": "how_buy", "label": "三、怎么买", "slide": 5,
     "subs": ["投资方案", "经营预测", "对赌目标", "风险控制", "股权架构说明"]},
    {"key": "equity_transaction", "label": "附 1 交易股权架构", "slide": 6},
    {"key": "equity_full_panel", "label": "附 2 完整股权架构", "slide": 7},
    {"key": "how_operate", "label": "四、怎么经营", "slide": 8,
     "subs": ["目标", "路径", "机制"]},
    {"key": "timeline", "label": "五、时间表", "slide": 9},
    {"key": "decisions", "label": "六、待决策事项", "slide": 10},
]


# ── 单维度深度分析 ──────────────────────────────────────────────

def analyze_single_dimension(data: dict[str, Any], dim: str) -> dict[str, Any]:
    """单维度深度分析（10 维度之一）。"""
    dim_data = data.get("dimensions", {}).get(dim, {})

    result: dict[str, Any] = {
        "meta": {
            "company": get_company_name(data),
            "dimension": dim,
            "dimension_label": DIMENSION_LABELS.get(dim, dim),
            "analyzed_at": datetime.now(timezone.utc).astimezone().isoformat(),
        },
        "raw": dim_data,
        "trend_analysis": {},
        "anomaly_analysis": [],
        "conclusion": "",
    }

    # 按维度分派专属分析
    if dim == "financial_data":
        result["trend_analysis"] = _analyze_financial_trend(dim_data)
        result["anomaly_analysis"] = _detect_financial_anomaly(dim_data)
        result["conclusion"] = _financial_conclusion(dim_data)
    elif dim == "equity_funding":
        result["trend_analysis"] = _analyze_equity_trend(dim_data)
        result["conclusion"] = _equity_conclusion(dim_data)
    elif dim == "patent_tech":
        result["trend_analysis"] = _analyze_patent_trend(dim_data)
        result["conclusion"] = _patent_conclusion(dim_data)
    elif dim == "human_resources":
        result["conclusion"] = _hr_conclusion(dim_data)
    elif dim == "legal_compliance":
        result["conclusion"] = _legal_conclusion(dim_data)
    else:
        result["conclusion"] = f"{DIMENSION_LABELS.get(dim, dim)} 维度数据已完整汇集，详见 raw 字段。"

    return result


def _analyze_financial_trend(fin: dict[str, Any]) -> dict[str, Any]:
    """分析财务趋势。"""
    revenue_yoy = fin.get("revenue_yoy")
    trend = "未知"
    if isinstance(revenue_yoy, (int, float)):
        trend = "高速增长" if revenue_yoy >= 30 else "稳健增长" if revenue_yoy >= 10 else "低速增长" if revenue_yoy >= 0 else "营收下滑"

    debt_ratio = fin.get("debt_ratio")
    debt = "未知"
    if isinstance(debt_ratio, (int, float)):
        debt = "健康" if debt_ratio < 50 else "偏高" if debt_ratio < 70 else "过高"

    return {
        "revenue_trend": trend,
        "debt_assessment": debt,
        "profit_yoy": fin.get("profit_yoy"),
        "gross_margin": fin.get("gross_margin"),
    }


def _detect_financial_anomaly(fin: dict[str, Any]) -> list[dict[str, Any]]:
    """检测财务异动。"""
    anomalies: list[dict[str, Any]] = []
    if isinstance(fin.get("gross_margin_yoy_pp_decline"), (int, float)) and fin["gross_margin_yoy_pp_decline"] >= 5:
        anomalies.append({
            "type": "盈利能力恶化",
            "indicator": "毛利率",
            "change": f"-{fin['gross_margin_yoy_pp_decline']}pp",
        })
    if isinstance(fin.get("operating_cashflow"), (int, float)) and fin["operating_cashflow"] < 0:
        anomalies.append({
            "type": "现金流恶化",
            "indicator": "经营活动现金流",
            "value": fin["operating_cashflow"],
        })
    return anomalies


def _financial_conclusion(fin: dict[str, Any]) -> str:
    parts: list[str] = []
    revenue_yoy = fin.get("revenue_yoy")
    if isinstance(revenue_yoy, (int, float)):
        if revenue_yoy >= 30:
            parts.append("企业营收高速增长")
        elif revenue_yoy < 0:
            parts.append("企业营收下滑需关注")
    debt = fin.get("debt_ratio")
    if isinstance(debt, (int, float)) and debt >= 70:
        parts.append("负债率过高存在偿债风险")
    return "；".join(parts) + "。" if parts else "财务数据待完善。"


def _analyze_equity_trend(eq: dict[str, Any]) -> dict[str, Any]:
    shareholders = eq.get("shareholders", [])
    top1 = max(shareholders, key=lambda x: x.get("share_ratio", 0), default={})
    top3_sum = sum(s.get("share_ratio", 0) for s in sorted(shareholders, key=lambda x: x.get("share_ratio", 0), reverse=True)[:3])
    return {
        "controller": top1.get("shareholder_name", "未知"),
        "controller_ratio": top1.get("share_ratio", 0),
        "top3_concentration": round(top3_sum, 1),
        "funding_round_count": len(eq.get("funding_history", [])),
    }


def _equity_conclusion(eq: dict[str, Any]) -> str:
    shareholders = eq.get("shareholders", [])
    has_pledge = any(s.get("pledge_status", "无质押") != "无质押" for s in shareholders)
    if has_pledge:
        return "存在股权质押情况，需关注质押比例与解押计划。"
    return "股权结构清晰，无重大质押/冻结风险。"


def _analyze_patent_trend(pt: dict[str, Any]) -> dict[str, Any]:
    inv_ratio = pt.get("invention_ratio")
    barrier = "未知"
    if isinstance(inv_ratio, (int, float)):
        barrier = "强" if inv_ratio >= 60 else "中" if inv_ratio >= 40 else "弱"
    return {
        "patent_total": pt.get("patent_total"),
        "invention_ratio": inv_ratio,
        "tech_barrier": barrier,
    }


def _patent_conclusion(pt: dict[str, Any]) -> str:
    inv = pt.get("invention_ratio")
    if isinstance(inv, (int, float)) and inv >= 60:
        return f"发明专利占比 {inv}%，技术壁垒强。"
    return "专利结构有提升空间。"


def _hr_conclusion(hr: dict[str, Any]) -> str:
    turnover = hr.get("turnover_rate")
    if isinstance(turnover, (int, float)) and turnover >= 20:
        return f"员工流失率 {turnover}%，团队稳定性需关注。"
    return "团队稳定性良好。"


def _legal_conclusion(legal: dict[str, Any]) -> str:
    status = legal.get("business_status", "未知")
    litigation_count = len(legal.get("litigation", []))
    if status != "正常" or litigation_count > 0:
        return f"经营状态{status}，涉诉 {litigation_count} 件，法务风险需重点关注。"
    return "工商合规、无重大涉诉，合规良好。"


# ── 多维度交叉分析 ──────────────────────────────────────────────

def analyze_cross_dimensions(
    data: dict[str, Any],
    combos: list[list[str]],
) -> dict[str, Any]:
    """多维度交叉分析。"""
    result: dict[str, Any] = {
        "meta": {
            "company": get_company_name(data),
            "analyzed_at": datetime.now(timezone.utc).astimezone().isoformat(),
        },
        "cross_analyses": [],
    }

    dims = data.get("dimensions", {})
    for combo in combos:
        insights: list[str] = []
        evidence: list[dict[str, Any]] = []

        if "financial_data" in combo and "equity_funding" in combo:
            fin = dims.get("financial_data", {})
            eq = dims.get("equity_funding", {})
            rev = fin.get("revenue")
            val = eq.get("latest_valuation")
            if isinstance(rev, (int, float)) and isinstance(val, (int, float)) and rev > 0:
                ps_ratio = round(val / rev, 2)
                insights.append(f"市销率 P/S = {ps_ratio}")
                evidence.append({"field": "PS", "value": ps_ratio, "formula": "latest_valuation / revenue"})

        if "patent_tech" in combo and "human_resources" in combo:
            pt = dims.get("patent_tech", {})
            hr = dims.get("human_resources", {})
            patent_total = pt.get("patent_total")
            rd_size = pt.get("rd_team_size") or hr.get("rd_team_size")
            if isinstance(patent_total, (int, float)) and isinstance(rd_size, (int, float)) and rd_size > 0:
                per_capita_patent = round(patent_total / rd_size, 2)
                insights.append(f"人均专利数 = {per_capita_patent} 件/人")
                evidence.append({"field": "per_capita_patent", "value": per_capita_patent, "formula": "patent_total / rd_team_size"})

        if "market_operations" in combo and "supply_chain" in combo:
            market = dims.get("market_operations", {})
            supply = dims.get("supply_chain", {})
            top3_customer = market.get("top3_customer_ratio")
            collection = supply.get("collection_rate")
            if isinstance(top3_customer, (int, float)) and isinstance(collection, (int, float)):
                risk_flag = "⚠️ 客户集中度高+回款弱" if top3_customer >= 60 and collection < 80 else "✅ 客户集中度与回款匹配"
                insights.append(risk_flag)

        result["cross_analyses"].append({
            "dims": combo,
            "insights": insights,
            "evidence": evidence,
        })

    return result


# ── 行业对标 ───────────────────────────────────────────────────

def benchmark_analysis(
    data: dict[str, Any],
    benchmark_type: str,
    target_dims: list[str],
    rank_by: str = "revenue",
    round_type: str | None = None,
    year_window: int = 2,
    custom_companies: list[str] | None = None,
) -> dict[str, Any]:
    """行业对标分析。

    注：对标数据来自外部数据源（MCP/Skill/Web），此处生成请求规范与占位结构。
    真实对标值需由上层 AI 通过 MCP 工具调用获取填入。
    """
    dims = data.get("dimensions", {})
    financial = dims.get("financial_data", {})
    patent = dims.get("patent_tech", {})
    hr = dims.get("human_resources", {})
    market = dims.get("market_operations", {})

    comparison: dict[str, Any] = {}

    def _add(indicator: str, value: Any, benchmark: Any = None) -> None:
        if value is None:
            return
        ratio = None
        position = "未知"
        color = "gray"
        if isinstance(value, (int, float)) and isinstance(benchmark, (int, float)) and benchmark != 0:
            ratio = round(value / benchmark, 2)
            if ratio >= 1.5:
                position, color = "显著领先", "green"
            elif ratio >= 1.1:
                position, color = "领先", "green"
            elif ratio >= 0.9:
                position, color = "平均水平", "yellow"
            elif ratio >= 0.6:
                position, color = "落后", "orange"
            else:
                position, color = "显著落后", "red"
        comparison[indicator] = {
            "company": value,
            "benchmark": benchmark,
            "ratio": ratio,
            "position": position,
            "color": color,
        }

    if "financial" in target_dims or "financial_data" in target_dims:
        _add("revenue", financial.get("revenue"), None)
        _add("revenue_yoy", financial.get("revenue_yoy"), None)
        _add("gross_margin", financial.get("gross_margin"), None)
        _add("net_margin", financial.get("net_margin"), None)
        _add("rd_expense_ratio", financial.get("rd_expense_ratio"), None)
        _add("debt_ratio", financial.get("debt_ratio"), None)

    if "patent" in target_dims or "patent_tech" in target_dims:
        _add("patent_total", patent.get("patent_total"), None)
        _add("invention_ratio", patent.get("invention_ratio"), None)

    if "hr" in target_dims or "human_resources" in target_dims:
        _add("total_employees", hr.get("total_employees"), None)
        _add("rd_ratio", hr.get("rd_ratio"), None)

    if "market" in target_dims or "market_operations" in target_dims:
        _add("market_share", market.get("market_share"), None)
        _add("industry_rank", market.get("industry_rank"), None)

    # 综合评分（简化）
    overall_score = 0.0
    scored = 0
    for ind_data in comparison.values():
        if ind_data.get("ratio") is not None:
            ratio = ind_data["ratio"]
            point = 5 if ratio >= 1.5 else 4 if ratio >= 1.1 else 3 if ratio >= 0.9 else 2 if ratio >= 0.6 else 1
            overall_score += point
            scored += 1
    avg_score = round(overall_score / scored, 2) if scored else 0

    return {
        "meta": {
            "company": get_company_name(data),
            "benchmark_type": benchmark_type,
            "rank_by": rank_by,
            "round_type": round_type,
            "year_window": year_window,
            "custom_companies": custom_companies,
            "generated_at": datetime.now(timezone.utc).astimezone().isoformat(),
        },
        "mcp_request": {
            "note": "对标数据需由 MCP 获取（鲸准/Wind/同花顺），此处为占位",
            "suggested_mcps": ["mcp__jingdata", "mcp__wind"],
            "target_indicators": list(comparison.keys()),
        },
        "benchmark_targets": [],
        "comparison": comparison,
        "overall_score": {
            "score": avg_score,
            "max": 5,
            "conclusion": "领先" if avg_score >= 4 else "平均" if avg_score >= 3 else "落后",
        },
    }


# ── 投资决策汇报报告生成（按 PPT 模板 6 章 + 2 附录） ─────────────

def generate_report(
    data: dict[str, Any],
    benchmark: dict[str, Any] | None = None,
    risk: dict[str, Any] | None = None,
    user_inputs: dict[str, Any] | None = None,
) -> str:
    """按 PPT 模板 61854 的 6 章 + 2 附录结构生成投资决策汇报报告（MD）。

    user_inputs 为用户在阶段 9 补录的对赌目标/时间表/待决策事项等字段。
    """
    user_inputs = user_inputs or {}
    dims = data.get("dimensions", {})
    basic = dims.get("company_basic", {})
    financial = dims.get("financial_data", {})
    equity = dims.get("equity_funding", {})
    legal = dims.get("legal_compliance", {})
    future = dims.get("future_planning", {})
    hr = dims.get("human_resources", {})
    patent = dims.get("patent_tech", {})
    product = dims.get("product_business", {})
    industry = dims.get("industry", {})
    # 注：market / supply 维度在当前模板中未直接引用，如新增章节再解构

    company_name = get_company_name(data)
    today = datetime.now().strftime("%Y-%m-%d")
    year_month = datetime.now().strftime("%Y 年 %m 月")

    project_title = user_inputs.get("project_title") or f"{company_name} 项目投资决策汇报"
    domain = user_inputs.get("domain") or basic.get("domain", "-")
    industry_name = user_inputs.get("industry") or basic.get("track_name", "-")
    author = user_inputs.get("author") or "-"
    project_status = data.get("meta", {}).get("project_status") or user_inputs.get("project_status") or "投前"

    lines: list[str] = [
        f"# {project_title}",
        "",
        f"> **领域-行业**：{domain}-{industry_name}",
        f"> **汇报人**：{author}",
        f"> **报告日期**：{year_month}",
        f"> **项目状态**：{project_status}",
        "",
        "---",
        "",
        "## 目录",
        "",
    ]
    for ch in PPT_CHAPTERS:
        lines.append(f"- {ch['label']}")
    lines += ["", "---", ""]

    # 一、为什么买
    lines += [
        f"## 一、为什么买 — {company_name}（简述原因）",
        "",
        "### 核心投资逻辑",
        "",
    ]
    advantages = _identify_advantages(dims)
    if advantages:
        for adv in advantages:
            lines.append(f"- **{adv['type']}**: {adv['desc']}")
    else:
        lines.append("*核心投资逻辑待补充*")
    lines += ["", "### 赛道判断", ""]
    lines.append(industry.get("development_trend", "*赛道判断待补充*"))
    lines += ["", "### 海尔协同", ""]
    lines.append(future.get("haier_cooperation_projects", "*海尔协同项目待补充*"))
    lines += ["", "**结论：** 本项目具备投资价值，建议推进。", "", "---", ""]

    # 二、买什么
    lines += [
        f"## 二、买什么 — {company_name}（标的核心分析）",
        "",
        "### 2.1 标的基本信息",
        "",
        "| 项目 | 内容 |",
        "|------|------|",
        f"| 企业名称 | {company_name} |",
        f"| 统一社会信用代码 | {basic.get('credit_code', '-')} |",
        f"| 成立时间 | {basic.get('founded_date', '-')} |",
        f"| 企业性质 | {basic.get('company_type', '-')} |",
        f"| 注册资本 | {basic.get('registered_capital', '-')} |",
        f"| 所属赛道 | {basic.get('track_name', '-')} |",
        f"| 发展阶段 | {basic.get('development_stage', '-')} |",
        "",
        "#### 前 5 大股东",
        "",
        "| 股东 | 持股 | 性质 | 实控人 | 质押/冻结 |",
        "|------|------|------|-------|----------|",
    ]
    for sh in sorted(equity.get("shareholders", []), key=lambda x: x.get("share_ratio", 0), reverse=True)[:5]:
        lines.append(
            f"| {sh.get('shareholder_name', '-')} | "
            f"{sh.get('share_ratio', '-')}% | "
            f"{sh.get('shareholder_type', '-')} | "
            f"{'是' if sh.get('is_controller') else '-'} | "
            f"{sh.get('pledge_status', '-')}/{sh.get('freeze_status', '-')} |"
        )
    lines += ["", "**结论：** 标的基本信息清晰，股权结构已穿透。", ""]

    lines += ["### 2.2 标的业务分析", "", product.get("business_description", "*业务分析待补充*"), "", "**结论：** 业务定位明确，具备赛道竞争力。", ""]

    lines += [
        "### 2.3 标的核心能力",
        "",
        f"- 核心技术领域：{patent.get('core_tech_areas', '-')}",
        f"- 研发团队规模：{patent.get('rd_team_size', '-')} 人",
        f"- 专利总量：{patent.get('patent_total', '-')} 件（发明占比 {patent.get('invention_ratio', '-')}%）",
        f"- 员工总数：{hr.get('total_employees', '-')} 人",
        "",
        "**结论：** 团队背景过硬，技术储备充分。",
        "",
    ]

    lines += [
        "### 2.4 标的财务分析",
        "",
        "| 指标 | 数值 |",
        "|------|------|",
        f"| 营业收入 | {financial.get('revenue', '-')} |",
        f"| 营收同比 | {financial.get('revenue_yoy', '-')}% |",
        f"| 归母净利润 | {financial.get('net_profit', '-')} |",
        f"| 毛利率 | {financial.get('gross_margin', '-')}% |",
        f"| 净利率 | {financial.get('net_margin', '-')}% |",
        f"| 资产负债率 | {financial.get('debt_ratio', '-')}% |",
        f"| 经营现金流 | {financial.get('operating_cashflow', '-')} |",
        "",
        "<!-- 插入财务趋势图：../dashboard/charts/financial_trend.png -->",
        "",
    ]

    if benchmark and benchmark.get("comparison"):
        lines += ["#### 行业对标", "", "| 指标 | 本公司 | 对标值 | 定位 |", "|------|--------|--------|------|"]
        for ind, cmp in benchmark["comparison"].items():
            lines.append(f"| {ind} | {cmp.get('company', '-')} | {cmp.get('benchmark', '-')} | {cmp.get('position', '-')} |")
        lines.append("")

    lines += ["**结论：** 财务整体健康，部分指标领先赛道。", ""]

    lines += [
        "### 2.5 标的法律分析",
        "",
        f"- 经营状态：{legal.get('business_status', '-')}",
        f"- 涉诉记录：{len(legal.get('litigation', []))} 条",
        f"- 行政处罚：{len(legal.get('penalty', []))} 条",
        "",
        "**结论：** 法务合规状况整体可控。",
        "",
    ]

    lines += ["### 2.6 尽调核心结论（含风险评估）", ""]
    if risk and risk.get("overall"):
        overall = risk["overall"]
        lines += [
            f"**综合评分**：{overall['score']}/100（{overall['grade']} 级）",
            f"**投资建议**：{overall['recommendation']}",
            "",
        ]
        for level, icon in [("red", "🔴 高风险"), ("yellow", "🟡 关注"), ("green", "🟢 优势")]:
            warnings = [w for w in risk.get("warnings", []) if w["level"] == level]
            if warnings:
                lines += [f"**{icon}（{len(warnings)} 项）**", ""]
                for w in warnings:
                    lines.append(f"- {w['label']} — {w.get('mitigation', '-')}")
                lines.append("")
    lines += ["**结论：** 综合尽调后建议 XX 推进。", "", "---", ""]

    # 三、怎么买
    lines += [
        f"## 三、怎么买 — {user_inputs.get('investment_plan_name', '投资方案')}（投资方案）",
        "",
        "### 3.1 投资方案",
        "",
        "| 项目 | 内容 |",
        "|------|------|",
        f"| 投前估值 | {user_inputs.get('pre_money_valuation', '-')} |",
        f"| 投资金额 | {user_inputs.get('investment_amount', '-')} |",
        f"| 交易架构 | {user_inputs.get('transaction_structure', '-')} |",
        f"| 核心条款 | {user_inputs.get('core_terms', '-')} |",
        "",
        "### 3.2 经营预测",
        "",
        future.get("strategy_plan", "*战略规划待补充*"),
        "",
        "### 3.3 对赌目标",
        "",
        user_inputs.get("bet_targets", "*对赌目标待用户补录*"),
        "",
        "### 3.4 风险控制",
        "",
    ]
    if risk and risk.get("warnings"):
        for w in risk["warnings"][:5]:
            lines.append(f"- **{w.get('label', '-')}** → {w.get('mitigation', '-')}")
    lines += [
        "",
        "### 3.5 股权架构说明",
        "",
        "股权架构要有两部分的内容：",
        "- 一部分展示本次交易的股权架构（详见附 1）",
        "- 一部分展示业务板块全部公司的架构（详见附 2）",
        "",
        "**结论：** 投资方案条款设计合理，风险控制到位。",
        "",
        "---",
        "",
    ]

    # 附 1
    lines += [
        "## 附 1 - 交易股权架构图",
        "",
        "> 展示本次交易的股权架构。",
        "",
        "<!-- 插入交易股权架构图：../dashboard/charts/equity_transaction.png -->",
        "",
        "图例：🔵 集团内部公司 / 🟠 股权收购标的公司 / ⚪ 外部公司或股东",
        "",
        "---",
        "",
    ]

    # 附 2
    lines += [
        "## 附 2 - 完整股权架构图（业务板块全部公司）",
        "",
        "> 完整展现业务板块下的公司架构，用于领导了解业务板块布局。",
        "",
        "<!-- 插入完整股权架构图：../dashboard/charts/equity_full_panel.png -->",
        "",
        "图例：🔵 集团内部公司 / 🟢 拟新设公司 / 🔴 拟注销公司 / ⚪ 外部公司或股东",
        "",
        "注：",
        "1. 需呈现该业务板块下所有的公司及每个公司的主营业务/定位",
        "2. 新设公司需本着\"注销一家才能新设一家\"的原则，需标注本板块待注销的公司",
        "",
        "---",
        "",
    ]

    # 四、怎么经营
    lines += [
        f"## 四、怎么经营 — {user_inputs.get('operation_plan_name', '经营方案')}（经营方案）",
        "",
        "### 4.1 目标（战略定位、引领目标）",
        "",
        future.get("strategy_plan", "*战略定位待补充*"),
        "",
        "### 4.2 路径（业务整合方案、关键项目、里程碑计划）",
        "",
        future.get("product_roadmap", "*业务路径待补充*"),
        "",
        "### 4.3 机制（团队分工、短中长激励机制）",
        "",
        f"- 核心团队：{len(hr.get('core_team', []))} 人",
        f"- 股权激励覆盖率：{hr.get('equity_incentive_ratio', '-')}%",
        f"- 上市规划：{future.get('ipo_plan', '-')}",
        "",
        "**结论：** 经营方案路径清晰，激励机制匹配。",
        "",
        "---",
        "",
    ]

    # 五、时间表
    lines += [
        "## 五、时间表",
        "",
        "### 投资推进时间节点计划",
        "",
        user_inputs.get("investment_timeline", "*时间表待用户补录（默认 T+10w 交割）*"),
        "",
        "<!-- 插入投资时间轴：../dashboard/charts/investment_timeline.png -->",
        "",
        "**结论：** 时间表可控，关键节点明确。",
        "",
        "---",
        "",
    ]

    # 六、待决策事项
    lines += [
        "## 六、待决策事项",
        "",
        user_inputs.get("decision_items", "*待决策事项待用户补录*"),
        "",
        "**结论：** 请投委会对上述事项进行审议。",
        "",
        "---",
        "",
        f"> **报告生成时间**：{today}",
        f"> **数据来源**：统一数据源（`data/unified_dataset.json`）",
        f"> **免责声明**：本报告基于内部数据与公开信息生成，仅供内部投研参考，不构成投资建议。",
        "",
    ]

    return "\n".join(lines)


def _identify_advantages(dims: dict[str, Any]) -> list[dict[str, str]]:
    """识别核心优势（用于'为什么买'）。"""
    advantages: list[dict[str, str]] = []
    fin = dims.get("financial_data", {})
    pt = dims.get("patent_tech", {})
    market = dims.get("market_operations", {})
    if isinstance(fin.get("revenue_yoy"), (int, float)) and fin["revenue_yoy"] >= 30:
        advantages.append({"type": "成长优势", "desc": f"营收增速 {fin['revenue_yoy']}%，高速成长"})
    if isinstance(pt.get("invention_ratio"), (int, float)) and pt["invention_ratio"] >= 60:
        advantages.append({"type": "技术优势", "desc": f"发明专利占比 {pt['invention_ratio']}%，技术壁垒强"})
    if isinstance(market.get("industry_rank"), (int, float)) and market["industry_rank"] <= 3:
        advantages.append({"type": "市场优势", "desc": f"赛道排名第 {market['industry_rank']}，行业领先"})
    return advantages


# ── CLI ────────────────────────────────────────────────────────
# 注：Word / PDF 导出由通用 skill 负责，本脚本不再实现：
#   - MD → Word: 调用 `docx` skill 的 docx-js，或 `pandoc md -o docx`
#   - MD → PDF:  调用 `pdf` skill，或 `pandoc md -o pdf`

def cmd_analyze_single(args: argparse.Namespace) -> None:
    data = load_json(args.data)
    result = analyze_single_dimension(data, args.dim)
    write_json(result, args.output)
    print(f"✅ 单维度分析 [{args.dim}]：{args.output}")


def cmd_analyze_cross(args: argparse.Namespace) -> None:
    data = load_json(args.data)
    combos = [
        [d.strip() for d in c.split("×")]
        for c in args.combos.split(",")
        if c.strip()
    ]
    result = analyze_cross_dimensions(data, combos)
    write_json(result, args.output)
    print(f"✅ 交叉分析：{args.output}")


def cmd_benchmark(args: argparse.Namespace) -> None:
    data = load_json(args.data)
    target_dims = [d.strip() for d in args.target_dims.split(",") if d.strip()]
    custom = [c.strip() for c in args.custom_companies.split(",")] if args.custom_companies else None
    result = benchmark_analysis(
        data=data,
        benchmark_type=args.benchmark_type,
        target_dims=target_dims,
        rank_by=args.rank_by,
        round_type=args.round_type,
        year_window=args.year_window,
        custom_companies=custom,
    )
    write_json(result, args.output)
    print(f"✅ 对标分析：{args.output}")


def cmd_report(args: argparse.Namespace) -> None:
    data = load_json(args.data)
    benchmark = load_json(args.benchmark) if args.benchmark else None
    risk = load_json(args.risk) if args.risk else None
    user_inputs = load_json(args.user_inputs) if args.user_inputs else {}

    md = generate_report(data=data, benchmark=benchmark, risk=risk, user_inputs=user_inputs)
    write_text(md, args.output)
    print(f"✅ 投资决策汇报（MD）：{args.output}")


def main() -> None:
    parser = argparse.ArgumentParser(description="投资决策汇报报告生成工具")
    sub = parser.add_subparsers(dest="command")

    p_s = sub.add_parser("analyze-single", help="单维度深度分析")
    p_s.add_argument("--data", required=True)
    p_s.add_argument("--dim", required=True, choices=list(DIMENSION_LABELS.keys()))
    p_s.add_argument("--output", required=True)
    p_s.set_defaults(func=cmd_analyze_single)

    p_c = sub.add_parser("analyze-cross", help="多维度交叉分析")
    p_c.add_argument("--data", required=True)
    p_c.add_argument("--combos", required=True, help="逗号分隔：financial_data×equity_funding,patent_tech×human_resources")
    p_c.add_argument("--output", required=True)
    p_c.set_defaults(func=cmd_analyze_cross)

    p_b = sub.add_parser("benchmark", help="行业对标分析")
    p_b.add_argument("--data", required=True)
    p_b.add_argument("--benchmark-type", required=True,
                     choices=["track_average", "track_top3", "same_round", "custom"])
    p_b.add_argument("--target-dims", required=True, help="逗号分隔：financial,patent,hr,market")
    p_b.add_argument("--rank-by", default="revenue")
    p_b.add_argument("--round-type", default=None)
    p_b.add_argument("--year-window", type=int, default=2)
    p_b.add_argument("--custom-companies", default=None)
    p_b.add_argument("--output", required=True)
    p_b.set_defaults(func=cmd_benchmark)

    p_r = sub.add_parser("report", help="生成投资决策汇报（MD，6 章+2 附录）")
    p_r.add_argument("--data", required=True)
    p_r.add_argument("--benchmark", default=None)
    p_r.add_argument("--risk", default=None)
    p_r.add_argument("--user-inputs", default=None, help="用户补录字段 JSON")
    p_r.add_argument("--output", required=True)
    p_r.set_defaults(func=cmd_report)

    args = parser.parse_args()
    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(1)
    args.func(args)


if __name__ == "__main__":
    main()
