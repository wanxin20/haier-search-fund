"""BP 关键信息结构化提取工具 — 七大维度全面提取 + 行业分析 + 异常检测。

使用方式：
    # 从解析结果中提取结构化信息
    python bp_extractor.py extract --parsed parsed_bp.json --output extracted.json

    # 带自定义关键词库提取
    python bp_extractor.py extract --parsed parsed_bp.json --keywords custom_keywords.json --output extracted.json

    # 提取行业分析信息
    python bp_extractor.py extract-industry --parsed parsed_bp.json --output industry_analysis.json

    # 异常检测
    python bp_extractor.py validate --extracted extracted.json --output validation_report.json

输入：bp_parser.py 的解析结果 JSON
输出：七大维度结构化数据 JSON
"""

from __future__ import annotations

import argparse
import re
import sys
from typing import Any

from bp_utils import load_json, save_json, utc_now_iso


# ── 默认关键词库 ────────────────────────────────────────────────

DEFAULT_KEYWORDS: dict[str, list[str]] = {
    "project_name": ["项目名称", "项目简称", "产品名称"],
    "company_name": ["公司名称", "企业名称", "公司全称", "公司简称"],
    "credit_code": ["统一社会信用代码", "信用代码", "营业执照"],
    "registered_date": ["成立时间", "注册时间", "成立日期", "注册日期"],
    "registered_location": ["注册地", "注册地址", "公司地址"],
    "registered_capital": ["注册资本", "注册资金"],
    "industry": ["所属行业", "行业领域", "行业分类", "赛道"],
    "sub_track": ["细分赛道", "细分领域", "子行业"],
    "core_products": ["核心产品", "主营产品", "核心服务", "主要产品"],
    "business_model": ["商业模式", "盈利模式", "业务模式", "营收模式"],
    "target_customers": ["目标客户", "客户群体", "目标客群", "目标市场"],
    "market_positioning": ["市场定位", "产品定位"],
    "core_competitiveness": ["核心竞争力", "竞争优势", "核心壁垒", "护城河"],
    "supply_chain_position": ["产业链位置", "价值链", "产业链环节"],
    "market_size": ["市场规模", "市场空间", "市场容量", "TAM", "SAM", "SOM"],
    "growth_rate": ["增长率", "增速", "复合增长率", "CAGR"],
    "market_share": ["市场份额", "市场占有率"],
    "competitive_landscape": ["竞争格局", "竞争对手", "竞品分析"],
    "industry_policy": ["行业政策", "政策支持", "产业政策"],
    "revenue": ["营业收入", "营收", "销售收入", "总收入"],
    "profit": ["净利润", "利润", "盈利"],
    "mau": ["月活", "月活跃用户", "MAU"],
    "dau": ["日活", "日活跃用户", "DAU"],
    "repurchase_rate": ["复购率", "回购率"],
    "arpu": ["客单价", "ARPU", "人均消费"],
    "cac": ["获客成本", "CAC", "用户获取成本"],
    "gross_margin": ["毛利率", "毛利"],
    "net_margin": ["净利率", "净利"],
    "funding_amount": ["融资金额", "融资额", "本轮融资"],
    "equity_dilution": ["出让股权", "稀释比例", "出让比例"],
    "valuation": ["估值", "投前估值", "投后估值"],
    "funding_usage": ["融资用途", "资金用途", "资金使用计划"],
    "funding_history": ["融资历史", "融资轮次", "历史融资", "融资历程"],
    "exit_strategy": ["退出方式", "退出机制", "退出路径"],
    "risks": ["风险", "潜在风险", "风险因素", "风险提示"],
    "development_plan": ["发展规划", "未来规划", "战略规划", "发展计划"],
    "core_team": ["核心团队", "创始团队", "管理团队", "高管团队"],
    "equity_structure": ["股权结构", "股东结构", "持股比例"],
}

# 模糊数字表述映射
FUZZY_NUMBER_MAP: dict[str, tuple[float, float]] = {
    "数千万": (2000, 9000),
    "数百万": (200, 900),
    "数亿": (20000, 90000),
    "数十亿": (100000, 900000),
    "上百万": (100, 999),
    "上千万": (1000, 9999),
    "上亿": (10000, 99999),
    "几百万": (200, 900),
    "几千万": (2000, 9000),
    "几亿": (20000, 90000),
    "近亿": (8000, 12000),
    "过亿": (10000, 50000),
}

# ── 预编译正则 ──────────────────────────────────────────────────

_RE_PERCENTAGE = re.compile(r"([\d.]+)\s*%")
_RE_NUMBER_PATTERNS: list[tuple[re.Pattern, float]] = [
    (re.compile(r"([\d,.]+)\s*亿\s*[元人民币美]*"), 10000),   # 亿 → 万
    (re.compile(r"([\d,.]+)\s*万\s*[元人民币美]*"), 1),       # 万 → 万
    (re.compile(r"([\d,.]+)\s*[元人民币美]+"), 0.0001),       # 元 → 万
]


# ── 文本搜索工具 ────────────────────────────────────────────────

def find_context(raw_text: str, keywords: list[str], context_chars: int = 500) -> str | None:
    """根据关键词在原文中查找上下文片段。"""
    for kw in keywords:
        idx = raw_text.find(kw)
        if idx >= 0:
            start = max(0, idx - 50)
            end = min(len(raw_text), idx + context_chars)
            return raw_text[start:end]
    return None


def extract_number(text: str, keywords: list[str]) -> tuple[float | None, str | None, bool]:
    """从文本中提取数值，返回 (数值, 原文表述, 是否模糊)。"""
    context = find_context(text, keywords)
    if context is None:
        return None, None, False

    # 检查模糊表述
    for fuzzy_text, (low, high) in FUZZY_NUMBER_MAP.items():
        if fuzzy_text in context:
            # 取中间值作为估算
            estimated = (low + high) / 2
            # 查找单位
            if "万" in context and "亿" not in context:
                return estimated, fuzzy_text, True
            elif "亿" in context:
                return estimated * 10000, fuzzy_text, True
            return estimated, fuzzy_text, True

    # 精确数字提取（使用预编译正则）
    for pattern, multiplier in _RE_NUMBER_PATTERNS:
        match = pattern.search(context)
        if match:
            num_str = match.group(1).replace(",", "")
            try:
                value = float(num_str) * multiplier
                return value, match.group(0), False
            except ValueError:
                continue

    return None, None, False


def extract_text_field(raw_text: str, keywords: list[str]) -> str | None:
    """提取文本字段。"""
    context = find_context(raw_text, keywords, context_chars=300)
    if context is None:
        return None

    # 尝试提取冒号后的内容
    for kw in keywords:
        pattern = rf"{re.escape(kw)}\s*[：:]\s*(.+?)(?:\n|$)"
        match = re.search(pattern, context)
        if match:
            return match.group(1).strip()

    return context.strip()[:200]  # 返回截断的上下文


def extract_list_field(raw_text: str, keywords: list[str]) -> list[str]:
    """提取列表字段。"""
    context = find_context(raw_text, keywords, context_chars=500)
    if context is None:
        return []

    items = []
    # 按常见分隔符拆分
    for kw in keywords:
        pattern = rf"{re.escape(kw)}\s*[：:]\s*(.+?)(?:\n\n|$)"
        match = re.search(pattern, context, re.DOTALL)
        if match:
            text = match.group(1)
            # 按顿号、逗号、分号、换行分割
            parts = re.split(r"[、,，;；\n]", text)
            items = [p.strip() for p in parts if p.strip() and len(p.strip()) < 100]
            break

    return items


# ── 核心提取逻辑 ────────────────────────────────────────────────

def extract_basic_info(raw_text: str, keywords: dict[str, list[str]]) -> dict[str, Any]:
    """提取项目主体基础信息。"""
    return {
        "project_name": extract_text_field(raw_text, keywords["project_name"]),
        "company_name": extract_text_field(raw_text, keywords["company_name"]),
        "credit_code": extract_text_field(raw_text, keywords["credit_code"]),
        "registered_date": extract_text_field(raw_text, keywords["registered_date"]),
        "registered_location": extract_text_field(raw_text, keywords["registered_location"]),
        "registered_capital": _extract_capital(raw_text, keywords),
        "equity_structure": [],  # 需从表格提取，占位
        "core_team": _extract_core_team(raw_text, keywords),
    }


def _extract_capital(raw_text: str, keywords: dict[str, list[str]]) -> dict[str, Any]:
    """提取注册资本。"""
    kws = keywords["registered_capital"]
    value, raw_expr, is_fuzzy = extract_number(raw_text, kws)
    return {
        "value": value,
        "raw": raw_expr,
        "fuzzy": is_fuzzy,
    }


def _extract_core_team(raw_text: str, keywords: dict[str, list[str]]) -> list[dict[str, Any]]:
    """提取核心团队信息。"""
    kws = keywords["core_team"]
    context = find_context(raw_text, kws, context_chars=2000)
    if not context:
        return []

    # 简单模式：按常见职位关键词识别团队成员
    team = []
    position_keywords = ["CEO", "CTO", "CFO", "COO", "CMO", "VP",
                         "创始人", "联合创始人", "总裁", "总经理",
                         "技术总监", "产品总监", "运营总监"]

    for pos_kw in position_keywords:
        if pos_kw in context:
            # 尝试提取姓名
            pattern = rf"(\S{{2,4}})\s*[,，/]?\s*{re.escape(pos_kw)}"
            match = re.search(pattern, context)
            name = match.group(1) if match else None

            member = {
                "name": name,
                "position": pos_kw,
                "background": None,
                "education": None,
                "experience": None,
                "stake_ratio": None,
                "experience_level": _classify_experience_level(context, pos_kw),
            }
            team.append(member)

    return team


def _classify_experience_level(context: str, position: str) -> str:
    """根据职位和背景分类经验等级。"""
    senior_keywords = ["CEO", "CTO", "创始人", "总裁", "院士", "博士", "教授", "10年以上"]
    mid_keywords = ["总监", "高级经理", "硕士", "5年以上"]

    for kw in senior_keywords:
        if kw in context or kw == position:
            return "资深"
    for kw in mid_keywords:
        if kw in context or kw == position:
            return "中等"
    return "初级"


def extract_business_info(raw_text: str, keywords: dict[str, list[str]]) -> dict[str, Any]:
    """提取财务/业务核心信息。"""
    return {
        "industry": extract_text_field(raw_text, keywords["industry"]),
        "sub_track": extract_text_field(raw_text, keywords["sub_track"]),
        "core_products": extract_list_field(raw_text, keywords["core_products"]),
        "business_model": extract_text_field(raw_text, keywords["business_model"]),
        "target_customers": extract_text_field(raw_text, keywords["target_customers"]),
        "market_positioning": extract_text_field(raw_text, keywords["market_positioning"]),
        "core_competitiveness": extract_list_field(raw_text, keywords["core_competitiveness"]),
        "supply_chain_position": extract_text_field(raw_text, keywords["supply_chain_position"]),
    }


def extract_market_info(raw_text: str, keywords: dict[str, list[str]]) -> dict[str, Any]:
    """提取市场分析信息。"""
    market_size_value, market_size_raw, _ = extract_number(
        raw_text, keywords["market_size"],
    )
    growth_value, _, _ = extract_number(
        raw_text, keywords["growth_rate"],
    )
    share_value, _, _ = extract_number(
        raw_text, keywords["market_share"],
    )

    return {
        "market_size_total": market_size_value,
        "market_size_segment": None,
        "market_size_raw": market_size_raw,
        "growth_rate": growth_value,
        "market_share": share_value,
        "competitive_landscape": extract_text_field(raw_text, keywords["competitive_landscape"]),
        "top_players": extract_list_field(raw_text, ["头部企业", "龙头企业", "主要玩家", "竞争对手"]),
        "competitive_advantage": extract_text_field(raw_text, ["自身优势", "我们的优势", "项目优势"]),
        "industry_policy": extract_text_field(raw_text, keywords["industry_policy"]),
        "market_pain_points": extract_list_field(raw_text, ["市场痛点", "行业痛点", "用户痛点"]),
        "solution": extract_text_field(raw_text, ["解决方案", "产品方案", "我们的方案"]),
    }


def extract_operation_info(raw_text: str, keywords: dict[str, list[str]]) -> dict[str, Any]:
    """提取运营数据信息。"""
    revenue_value, revenue_raw, _ = extract_number(raw_text, keywords["revenue"])
    profit_value, profit_raw, _ = extract_number(raw_text, keywords["profit"])
    mau_value, _, _ = extract_number(raw_text, keywords["mau"])
    dau_value, _, _ = extract_number(raw_text, keywords["dau"])

    return {
        "revenue_latest": revenue_value,
        "revenue_latest_raw": revenue_raw,
        "profit_latest": profit_value,
        "profit_latest_raw": profit_raw,
        "mau": mau_value,
        "dau": dau_value,
        "user_growth_data": extract_text_field(raw_text, ["用户增长", "增长数据"]),
        "repurchase_rate": _extract_percentage(raw_text, keywords["repurchase_rate"]),
        "arpu": _extract_percentage(raw_text, keywords["arpu"]),
        "cac": _extract_percentage(raw_text, keywords["cac"]),
        "production_capacity": extract_text_field(raw_text, ["产能", "生产能力"]),
        "sales_volume": extract_text_field(raw_text, ["销量", "销售量"]),
        "key_customers": extract_list_field(raw_text, ["合作客户", "头部客户", "主要客户"]),
    }


def _extract_percentage(raw_text: str, keywords: list[str]) -> float | None:
    """提取百分比数值。"""
    context = find_context(raw_text, keywords, context_chars=200)
    if context is None:
        return None

    match = _RE_PERCENTAGE.search(context)
    if match:
        try:
            return float(match.group(1))
        except ValueError:
            return None
    return None


def extract_financial_info(raw_text: str, keywords: dict[str, list[str]]) -> dict[str, Any]:
    """提取财务数据信息。"""
    gross_margin = _extract_percentage(raw_text, keywords["gross_margin"])
    net_margin = _extract_percentage(raw_text, keywords["net_margin"])

    return {
        "financial_statements": [],  # 需从表格提取
        "financial_forecast": [],
        "gross_margin": gross_margin,
        "net_margin": net_margin,
        "roi": _extract_percentage(raw_text, ["ROI", "投资回报率"]),
        "cashflow_status": extract_text_field(raw_text, ["现金流", "现金流状况"]),
    }


def extract_funding_info(raw_text: str, keywords: dict[str, list[str]]) -> dict[str, Any]:
    """提取融资相关信息。"""
    amount_value, amount_raw, amount_fuzzy = extract_number(
        raw_text, keywords["funding_amount"],
    )
    valuation_value, valuation_raw, _ = extract_number(
        raw_text, keywords["valuation"],
    )
    equity_value = _extract_percentage(
        raw_text, keywords["equity_dilution"],
    )

    return {
        "current_funding_amount": amount_value,
        "current_funding_amount_raw": amount_raw,
        "current_funding_amount_fuzzy": amount_fuzzy,
        "equity_dilution": equity_value,
        "valuation": valuation_value,
        "valuation_raw": valuation_raw,
        "funding_usage": [],  # 需从表格/列表提取
        "funding_history": _extract_funding_history(raw_text, keywords),
        "exit_strategy": extract_text_field(raw_text, keywords["exit_strategy"]),
        "exit_timeline": extract_text_field(raw_text, ["退出周期", "退出时间"]),
    }


def _extract_funding_history(raw_text: str, keywords: dict[str, list[str]]) -> list[dict[str, Any]]:
    """提取历史融资轮次。"""
    kws = keywords["funding_history"]
    context = find_context(raw_text, kws, context_chars=1000)
    if not context:
        return []

    history = []
    rounds = ["种子轮", "天使轮", "Pre-A轮", "A轮", "A+轮", "B轮", "B+轮",
              "C轮", "C+轮", "D轮", "Pre-IPO", "Seed", "Angel"]

    for round_name in rounds:
        if round_name in context:
            history.append({
                "round": round_name,
                "amount": None,
                "amount_raw": None,
                "investor": None,
                "date": None,
            })

    return history


def extract_risk_info(raw_text: str, keywords: dict[str, list[str]]) -> dict[str, Any]:
    """提取风险与规划信息。"""
    return {
        "risks": _extract_risks(raw_text, keywords),
        "risk_mitigation": extract_list_field(raw_text, ["风险应对", "应对措施", "应对策略"]),
        "plan_short": extract_text_field(raw_text, ["短期规划", "一年内", "近期目标"]),
        "plan_mid": extract_text_field(raw_text, ["中期规划", "三年", "中期目标"]),
        "plan_long": extract_text_field(raw_text, ["长期规划", "五年", "远期目标", "长期目标"]),
        "milestone_progress": extract_text_field(raw_text, ["里程碑", "落地进度", "进展"]),
    }


def _extract_risks(raw_text: str, keywords: dict[str, list[str]]) -> list[dict[str, Any]]:
    """提取风险列表。"""
    risk_types = {
        "行业": ["行业风险", "行业政策"],
        "政策": ["政策风险", "监管风险"],
        "市场": ["市场风险", "竞争风险"],
        "技术": ["技术风险", "技术迭代"],
    }

    risks = []
    for risk_type, risk_keywords in risk_types.items():
        text = extract_text_field(raw_text, risk_keywords)
        if text:
            risks.append({
                "type": risk_type,
                "description": text,
                "severity": "中",  # 默认中等，可后续人工调整
            })

    return risks


# ── 信息完整度计算 ──────────────────────────────────────────────

COMPLETENESS_WEIGHTS: dict[str, dict[str, Any]] = {
    "basic_info": {
        "weight": 0.20,
        "required_fields": ["project_name", "company_name", "core_team"],
    },
    "business_info": {
        "weight": 0.15,
        "required_fields": ["industry", "core_products", "business_model"],
    },
    "market_info": {
        "weight": 0.10,
        "required_fields": ["market_size_total", "growth_rate", "competitive_landscape"],
    },
    "operation_info": {
        "weight": 0.10,
        "required_fields": ["revenue_history"],
    },
    "financial_info": {
        "weight": 0.15,
        "required_fields": ["financial_statements", "gross_margin"],
    },
    "funding_info": {
        "weight": 0.20,
        "required_fields": ["current_funding_amount", "valuation", "funding_history"],
    },
    "risk_info": {
        "weight": 0.10,
        "required_fields": ["risks", "plan_short"],
    },
}


def calculate_completeness(extracted: dict[str, Any]) -> dict[str, Any]:
    """计算信息完整度评分。"""
    dimension_scores: dict[str, float] = {}
    missing_fields: list[str] = []
    total_score = 0.0

    for dim_key, dim_config in COMPLETENESS_WEIGHTS.items():
        dim_data = extracted.get(dim_key, {})
        required = dim_config["required_fields"]
        weight = dim_config["weight"]

        filled = 0
        for field in required:
            value = dim_data.get(field)
            if value is not None and value != [] and value != "" and value != {}:
                # 特殊处理注册资本等嵌套结构
                if isinstance(value, dict) and value.get("value") is None:
                    missing_fields.append(f"{dim_key}.{field}")
                else:
                    filled += 1
            else:
                missing_fields.append(f"{dim_key}.{field}")

        fill_rate = filled / len(required) if required else 0
        dim_score = round(fill_rate * 100, 1)
        dimension_scores[dim_key] = dim_score
        total_score += fill_rate * weight

    total_score = round(total_score * 100, 1)

    # 评级
    if total_score >= 80:
        level = "信息充分"
    elif total_score >= 60:
        level = "信息基本完整"
    elif total_score >= 40:
        level = "信息不足"
    else:
        level = "信息严重缺失"

    return {
        "total_score": total_score,
        "level": level,
        "dimension_scores": dimension_scores,
        "missing_fields": missing_fields,
        "missing_count": len(missing_fields),
    }


# ── 完整提取流程 ────────────────────────────────────────────────

def extract_all(parsed: dict[str, Any], custom_keywords: dict[str, list[str]] | None = None) -> dict[str, Any]:
    """执行七大维度全面提取。"""
    raw_text = parsed.get("raw_text", "")
    keywords = {**DEFAULT_KEYWORDS}
    if custom_keywords:
        keywords.update(custom_keywords)

    extracted = {
        "file_name": parsed.get("file_name", ""),
        "file_format": parsed.get("file_format", ""),
        "parsed_at": parsed.get("parsed_at", ""),
        "extracted_at": utc_now_iso(),
        "basic_info": extract_basic_info(raw_text, keywords),
        "business_info": extract_business_info(raw_text, keywords),
        "market_info": extract_market_info(raw_text, keywords),
        "operation_info": extract_operation_info(raw_text, keywords),
        "financial_info": extract_financial_info(raw_text, keywords),
        "funding_info": extract_funding_info(raw_text, keywords),
        "risk_info": extract_risk_info(raw_text, keywords),
    }

    # 计算完整度
    extracted["completeness"] = calculate_completeness(extracted)

    return extracted


# ── 行业分析提取 ────────────────────────────────────────────────

def extract_industry_analysis(parsed: dict[str, Any]) -> dict[str, Any]:
    """提取行业分析维度信息。"""
    raw_text = parsed.get("raw_text", "")

    return {
        "file_name": parsed.get("file_name", ""),
        "extracted_at": utc_now_iso(),
        "industry_analysis": {
            "industry_summary": extract_text_field(raw_text, ["行业概述", "行业简介", "行业总结"]),
            "development_history": extract_text_field(raw_text, ["发展历程", "行业历史", "发展轨迹"]),
            "development_stage": extract_text_field(raw_text, ["发展阶段", "所处阶段", "行业阶段"]),
            "policies": extract_list_field(raw_text, ["行业政策", "政策法规", "国家政策"]),
            "key_technologies": extract_list_field(raw_text, ["关键技术", "核心技术", "技术路线"]),
            "tech_route_diff": extract_text_field(raw_text, ["技术差异", "路线差异", "技术路线对比"]),
            "business_model_drivers": extract_list_field(raw_text, ["驱动因素", "增长驱动", "发展动力"]),
            "business_model_constraints": extract_list_field(raw_text, ["限制因素", "发展瓶颈", "制约因素"]),
            "market_ceiling": None,
            "market_penetration": _extract_percentage(raw_text, ["渗透率", "市场渗透"]),
            "market_size_actual": None,
            "market_growth_forecast": extract_text_field(raw_text, ["增速预测", "增长预测", "市场预测"]),
            "player_types": extract_list_field(raw_text, ["玩家类型", "企业类型", "参与者"]),
            "localization_rate": _extract_percentage(raw_text, ["国产化率", "国产替代"]),
            "concentration_cr3": _extract_percentage(raw_text, ["CR3", "前三集中度"]),
            "concentration_cr5": _extract_percentage(raw_text, ["CR5", "前五集中度"]),
            "market_shares": [],
            "new_entrants": None,
            "substitutes": None,
        },
        "company_analysis": {
            "team_match_analysis": extract_text_field(raw_text, ["团队匹配", "团队评估"]),
            "strategy_fit": extract_text_field(raw_text, ["战略适配", "战略匹配"]),
            "model_stability": extract_text_field(raw_text, ["模式稳定", "商业模式可持续"]),
            "disruption_analysis": extract_text_field(raw_text, ["颠覆性", "创新性分析"]),
            "cashflow_stage": extract_text_field(raw_text, ["现金流阶段", "发展阶段"]),
            "growth_quality": extract_text_field(raw_text, ["增长质量", "增长健康度"]),
            "growth_constraints": extract_list_field(raw_text, ["增长约束", "增长限制", "发展瓶颈"]),
            "growth_driver": extract_text_field(raw_text, ["增长驱动", "增长动力", "驱动力"]),
        },
    }


# ── 异常检测 ────────────────────────────────────────────────────

def validate_extracted(extracted: dict[str, Any]) -> dict[str, Any]:
    """对提取结果进行异常检测。"""
    anomalies: list[dict[str, Any]] = []

    # 1. 行业排名验证（检测过度乐观的自述排名）
    market_info = extracted.get("market_info", {})
    market_share = market_info.get("market_share")
    if market_share and market_share > 50:
        anomalies.append({
            "check": "rank_verification",
            "field": "market_share",
            "value": market_share,
            "status": "warning",
            "detail": f"市场份额自述 {market_share}%，超过 50%，建议与公开数据对比验证",
        })

    # 2. 市场空间验证
    market_size = market_info.get("market_size_total")
    if market_size and market_size > 1000000:  # 超过万亿
        anomalies.append({
            "check": "market_size_verification",
            "field": "market_size_total",
            "value": market_size,
            "status": "warning",
            "detail": f"市场规模自述 {market_size} 万元（超万亿），建议核实数据来源",
        })

    # 3. 财务数据一致性检测
    financial_info = extracted.get("financial_info", {})
    gross_margin = financial_info.get("gross_margin")
    net_margin = financial_info.get("net_margin")
    if gross_margin is not None and net_margin is not None:
        if net_margin > gross_margin:
            anomalies.append({
                "check": "financial_consistency",
                "field": "net_margin_vs_gross_margin",
                "value": {"gross_margin": gross_margin, "net_margin": net_margin},
                "status": "error",
                "detail": f"净利率({net_margin}%)高于毛利率({gross_margin}%)，数据矛盾",
            })

    # 4. 融资金额合理性
    funding_info = extracted.get("funding_info", {})
    funding_amount = funding_info.get("current_funding_amount")
    valuation = funding_info.get("valuation")
    equity = funding_info.get("equity_dilution")
    if funding_amount and valuation and equity:
        expected_equity = (funding_amount / (valuation + funding_amount)) * 100
        if abs(expected_equity - equity) > 10:
            anomalies.append({
                "check": "funding_consistency",
                "field": "funding_equity_valuation",
                "value": {
                    "funding_amount": funding_amount,
                    "valuation": valuation,
                    "equity_stated": equity,
                    "equity_calculated": round(expected_equity, 1),
                },
                "status": "warning",
                "detail": f"融资金额/估值/股权比例不一致：计算值 {round(expected_equity, 1)}% vs 自述 {equity}%",
            })

    # 5. 信息完整度
    completeness = extracted.get("completeness", {})
    completeness_score = completeness.get("total_score", 0)
    completeness_status = "pass" if completeness_score >= 60 else "warning" if completeness_score >= 40 else "error"

    return {
        "file_name": extracted.get("file_name", ""),
        "validated_at": utc_now_iso(),
        "anomalies": anomalies,
        "anomaly_count": len(anomalies),
        "has_errors": any(a["status"] == "error" for a in anomalies),
        "has_warnings": any(a["status"] == "warning" for a in anomalies),
        "completeness_score": completeness_score,
        "completeness_status": completeness_status,
        "checks_summary": {
            "rank_verification": "pass" if not any(a["check"] == "rank_verification" for a in anomalies) else "warning",
            "market_size_verification": "pass" if not any(a["check"] == "market_size_verification" for a in anomalies) else "warning",
            "financial_consistency": "pass" if not any(a["check"] == "financial_consistency" for a in anomalies) else "error",
            "completeness_check": completeness_status,
        },
    }


# ── CLI 入口 ────────────────────────────────────────────────────

def cmd_extract(args: argparse.Namespace) -> None:
    """从解析结果中提取结构化信息。"""
    parsed = load_json(args.parsed)
    custom_keywords = load_json(args.keywords) if args.keywords else None
    extracted = extract_all(parsed, custom_keywords)
    save_json(args.output, extracted)

    completeness = extracted["completeness"]
    print(f"✅ 结构化提取完成: {extracted['file_name']}")
    print(f"   信息完整度: {completeness['total_score']} 分（{completeness['level']}）")
    print(f"   缺失字段: {completeness['missing_count']} 个")


def cmd_extract_industry(args: argparse.Namespace) -> None:
    """提取行业分析信息。"""
    parsed = load_json(args.parsed)
    result = extract_industry_analysis(parsed)
    save_json(args.output, result)
    print(f"✅ 行业分析提取完成: {result['file_name']}")


def cmd_validate(args: argparse.Namespace) -> None:
    """对提取结果进行异常检测。"""
    extracted = load_json(args.extracted)
    report = validate_extracted(extracted)
    save_json(args.output, report)

    print(f"✅ 异常检测完成: {report['file_name']}")
    print(f"   异常数量: {report['anomaly_count']}（错误: {sum(1 for a in report['anomalies'] if a['status'] == 'error')}，警告: {sum(1 for a in report['anomalies'] if a['status'] == 'warning')}）")
    print(f"   信息完整度: {report['completeness_score']} 分")


def main() -> None:
    """命令行入口。"""
    parser = argparse.ArgumentParser(description="BP 关键信息结构化提取工具")
    subparsers = parser.add_subparsers(dest="command", help="提取命令")

    # extract
    p_extract = subparsers.add_parser("extract", help="从解析结果中提取结构化信息")
    p_extract.add_argument("--parsed", required=True, help="解析结果 JSON 文件")
    p_extract.add_argument("--keywords", default=None, help="自定义关键词库 JSON")
    p_extract.add_argument("--output", required=True, help="输出 JSON 路径")
    p_extract.set_defaults(func=cmd_extract)

    # extract-industry
    p_industry = subparsers.add_parser("extract-industry", help="提取行业分析信息")
    p_industry.add_argument("--parsed", required=True, help="解析结果 JSON 文件")
    p_industry.add_argument("--output", required=True, help="输出 JSON 路径")
    p_industry.set_defaults(func=cmd_extract_industry)

    # validate
    p_validate = subparsers.add_parser("validate", help="对提取结果进行异常检测")
    p_validate.add_argument("--extracted", required=True, help="提取结果 JSON 文件")
    p_validate.add_argument("--output", required=True, help="输出 JSON 路径")
    p_validate.set_defaults(func=cmd_validate)

    args = parser.parse_args()
    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(1)
    args.func(args)


if __name__ == "__main__":
    main()
