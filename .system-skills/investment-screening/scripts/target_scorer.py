"""投资标的定量评分工具 — 企业评价(60分) + 技术评价(30分) + 集团合作赋分(10分)。

使用方式：
    # 计算企业评价得分
    python target_scorer.py score-enterprise --data enterprise_data.json --track "人工智能" --output enterprise_scores.json

    # 计算技术评价得分
    python target_scorer.py score-technology --data tech_data.json --track "人工智能" --output tech_scores.json

    # 计算集团合作赋分
    python target_scorer.py score-cooperation --data cooperation_data.json --output cooperation_scores.json

    # 计算综合得分
    python target_scorer.py score-total --enterprise e.json --technology t.json --cooperation c.json --output total.json

输入 JSON 格式（enterprise_data.json）：
{
    "track": "人工智能",
    "companies": [
        {
            "name": "XX科技有限公司",
            "credit_code": "91110000XXXXXXXXXX",
            "indicators": {
                "revenue_scale_percentile": 0.05,
                "revenue_growth_rate": 0.35,
                "market_share": 0.08,
                "industry_rank": 3,
                "top_customer_ratio": 0.45,
                "debt_ratio": 0.42,
                "gross_margin_percentile": 0.15,
                "operating_cashflow": 5000000,
                "current_ratio": 1.8,
                "funding_stage": "C",
                "funding_amount_percentile": 0.10,
                "rd_ratio": 0.12,
                "employee_growth_rate": 0.25,
                "admin_penalty_count": 0,
                "admin_penalty_severe": false,
                "litigation_count": 0,
                "litigation_criminal": false,
                "business_status": "normal"
            }
        }
    ]
}
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


# ── 企业评价模型指标评分规则 ────────────────────────────────────

def score_revenue_scale(percentile: float | None) -> float:
    """营收规模评分（按赛道分位数）。"""
    if percentile is None:
        return None
    if percentile <= 0.10:
        return 10
    elif percentile <= 0.20:
        return 8
    elif percentile <= 0.30:
        return 6
    elif percentile <= 0.50:
        return 4
    else:
        return 2


def score_revenue_growth(rate: float | None) -> float:
    """营收增长率评分。"""
    if rate is None:
        return None
    if rate >= 0.50:
        return 10
    elif rate >= 0.30:
        return 8
    elif rate >= 0.10:
        return 6
    elif rate >= 0:
        return 4
    else:
        return 0


def score_market_share(share: float | None) -> float:
    """市场占有率评分。"""
    if share is None:
        return None
    if share >= 0.10:
        return 10
    elif share >= 0.05:
        return 8
    elif share >= 0.01:
        return 6
    else:
        return 4


def score_industry_rank(rank: int | None) -> float:
    """赛道行业排名评分。"""
    if rank is None:
        return None
    if rank <= 5:
        return 10
    elif rank <= 10:
        return 8
    elif rank <= 20:
        return 6
    elif rank <= 30:
        return 4
    else:
        return 2


def score_top_customer_ratio(ratio: float | None) -> float:
    """头部客户占比评分。"""
    if ratio is None:
        return None
    if ratio >= 0.50:
        return 10
    elif ratio >= 0.30:
        return 8
    elif ratio >= 0.10:
        return 6
    else:
        return 4


def score_debt_ratio(ratio: float | None) -> float:
    """资产负债率评分（U型评分，30%-50%最优）。"""
    if ratio is None:
        return None
    if ratio < 0:
        return 0  # 资不抵债
    if 0.30 <= ratio <= 0.50:
        return 10
    elif (0.20 <= ratio < 0.30) or (0.50 < ratio <= 0.60):
        return 8
    elif (0.10 <= ratio < 0.20) or (0.60 < ratio <= 0.70):
        return 6
    elif ratio < 0.10 or ratio >= 0.70:
        return 4
    return 4


def score_gross_margin(percentile: float | None) -> float:
    """毛利率评分（按赛道分位数）。"""
    return score_revenue_scale(percentile)  # 同分位数逻辑


def score_operating_cashflow(amount: float | None) -> float:
    """经营活动现金流净额评分。"""
    if amount is None:
        return None
    if amount > 0:
        return 10
    elif amount >= -5_000_000:
        return 6
    elif amount >= -10_000_000:
        return 4
    else:
        return 0


def score_current_ratio(ratio: float | None) -> float:
    """流动比率评分。"""
    if ratio is None:
        return None
    if ratio >= 2.0:
        return 10
    elif ratio >= 1.5:
        return 8
    elif ratio >= 1.0:
        return 6
    elif ratio >= 0.5:
        return 4
    else:
        return 0


FUNDING_STAGE_SCORES: dict[str, float] = {
    "IPO": 10, "Pre-IPO": 10,
    "D": 9, "C+": 9, "C": 8,
    "B+": 7, "B": 6,
    "A+": 5, "A": 4, "Pre-A": 3,
    "天使": 2, "Angel": 2, "种子": 2, "Seed": 2,
}


def score_funding_stage(stage: str | None, amount_percentile: float | None) -> float:
    """融资轮次/金额评分。"""
    if stage is None:
        return None
    base = FUNDING_STAGE_SCORES.get(stage, 2)
    bonus = 0
    if amount_percentile is not None and amount_percentile <= 0.10:
        bonus = 2
    elif amount_percentile is not None and amount_percentile <= 0.30:
        bonus = 1
    return min(base + bonus, 10)


def score_rd_ratio(ratio: float | None) -> float:
    """研发投入占比评分。"""
    if ratio is None:
        return None
    if ratio >= 0.15:
        return 10
    elif ratio >= 0.10:
        return 8
    elif ratio >= 0.05:
        return 6
    elif ratio >= 0.03:
        return 4
    else:
        return 2


def score_employee_growth(rate: float | None) -> float:
    """员工数量增长率评分。"""
    if rate is None:
        return None
    if rate >= 0.30:
        return 10
    elif rate >= 0.20:
        return 8
    elif rate >= 0.10:
        return 6
    elif rate >= 0:
        return 4
    else:
        return 0


def score_admin_penalty(count: int | None, severe: bool = False) -> float:
    """行政处罚记录评分。"""
    if count is None:
        return None
    if count == 0:
        return 10
    elif count == 1 and not severe:
        return 6
    else:
        return 0


def score_litigation(count: int | None, criminal: bool = False) -> float:
    """司法涉诉记录评分。"""
    if count is None:
        return None
    if count == 0:
        return 10
    elif count == 1 and not criminal:
        return 6
    else:
        return 0


def score_business_status(status: str | None) -> float:
    """企业经营存续状态评分。"""
    if status is None:
        return None
    status_lower = status.lower()
    if status_lower in ("normal", "正常", "存续"):
        return 10
    elif status_lower in ("abnormal", "异常"):
        return 4
    else:
        return 0


# ── 企业模型维度计算 ────────────────────────────────────────────

def calculate_enterprise_scores(indicators: dict[str, Any]) -> dict[str, Any]:
    """计算企业评价模型各维度得分（总分 60 分）。"""

    # 各指标评分
    scores = {
        "revenue_scale": score_revenue_scale(indicators.get("revenue_scale_percentile")),
        "revenue_growth": score_revenue_growth(indicators.get("revenue_growth_rate")),
        "market_share": score_market_share(indicators.get("market_share")),
        "industry_rank": score_industry_rank(indicators.get("industry_rank")),
        "top_customer_ratio": score_top_customer_ratio(indicators.get("top_customer_ratio")),
        "debt_ratio": score_debt_ratio(indicators.get("debt_ratio")),
        "gross_margin": score_gross_margin(indicators.get("gross_margin_percentile")),
        "operating_cashflow": score_operating_cashflow(indicators.get("operating_cashflow")),
        "current_ratio": score_current_ratio(indicators.get("current_ratio")),
        "funding_stage": score_funding_stage(
            indicators.get("funding_stage"),
            indicators.get("funding_amount_percentile"),
        ),
        "rd_ratio": score_rd_ratio(indicators.get("rd_ratio")),
        "employee_growth": score_employee_growth(indicators.get("employee_growth_rate")),
        "admin_penalty": score_admin_penalty(
            indicators.get("admin_penalty_count"),
            indicators.get("admin_penalty_severe", False),
        ),
        "litigation": score_litigation(
            indicators.get("litigation_count"),
            indicators.get("litigation_criminal", False),
        ),
        "business_status": score_business_status(indicators.get("business_status")),
    }

    # 维度计算：dimension_score = Σ(indicator_score × indicator_weight)
    # 权重来自需求规格，各维度指标权重之和恰好等于维度满分，无需额外缩放
    dimensions = {}

    def _dim_score(keys: list[str], weight: float) -> float:
        """计算单维度得分，缺省指标用同维度均值填充。"""
        vals = [scores[k] for k in keys]
        valid = [v for v in vals if v is not None]
        avg = sum(valid) / len(valid) if valid else 5.0
        filled = [v if v is not None else avg for v in vals]
        return round(sum(s * weight for s in filled), 1)

    dimensions["operation"] = _dim_score(
        ["revenue_scale", "revenue_growth", "market_share"], 0.4,
    )
    dimensions["industry_position"] = _dim_score(
        ["industry_rank", "top_customer_ratio"], 0.6,
    )
    dimensions["financial_health"] = _dim_score(
        ["debt_ratio", "gross_margin", "operating_cashflow", "current_ratio"], 0.3,
    )
    dimensions["growth_potential"] = _dim_score(
        ["funding_stage", "rd_ratio", "employee_growth"], 0.4,
    )
    dimensions["compliance"] = _dim_score(
        ["admin_penalty", "litigation", "business_status"], 0.4,
    )

    # 总分（上限 60 分）
    total = round(sum(dimensions.values()), 1)
    total = min(total, 60.0)

    # 数据缺失统计
    missing_count = sum(1 for s in scores.values() if s is None)

    return {
        "indicator_scores": {k: v for k, v in scores.items() if v is not None},
        "dimension_scores": dimensions,
        "total_score": total,
        "missing_count": missing_count,
        "missing_rate": round(missing_count / len(scores), 2),
    }


# ── 技术评价模型指标评分规则 ────────────────────────────────────

def score_patent_count(percentile: float | None) -> float:
    """专利申请总量评分（按赛道分位数）。"""
    return score_revenue_scale(percentile)


def score_invention_ratio(ratio: float | None) -> float:
    """发明专利占比评分。"""
    if ratio is None:
        return None
    if ratio >= 0.60:
        return 10
    elif ratio >= 0.40:
        return 8
    elif ratio >= 0.20:
        return 6
    else:
        return 4


def score_rd_staff_ratio(ratio: float | None) -> float:
    """研发人员占比评分。"""
    if ratio is None:
        return None
    if ratio >= 0.30:
        return 10
    elif ratio >= 0.20:
        return 8
    elif ratio >= 0.10:
        return 6
    elif ratio >= 0.05:
        return 4
    else:
        return 2


def score_core_patent_count(count: int | None) -> float:
    """核心专利数量评分。"""
    if count is None:
        return None
    if count >= 10:
        return 10
    elif count >= 5:
        return 8
    elif count >= 1:
        return 6
    else:
        return 2


def score_patent_grant_rate(rate: float | None) -> float:
    """专利授权率评分。"""
    if rate is None:
        return None
    if rate >= 0.80:
        return 10
    elif rate >= 0.60:
        return 8
    elif rate >= 0.40:
        return 6
    else:
        return 4


def score_standard_participation(count: int | None, level: str | None = None) -> float:
    """技术标准参与度评分。"""
    if count is None:
        return None
    if count >= 3:
        return 10
    elif count >= 1:
        return 8
    elif level and level in ("团体", "group"):
        return 6
    else:
        return 0


def score_tech_conversion_ratio(ratio: float | None) -> float:
    """技术成果转化收入占比评分。"""
    if ratio is None:
        return None
    if ratio >= 0.40:
        return 10
    elif ratio >= 0.20:
        return 8
    elif ratio >= 0.10:
        return 6
    else:
        return 4


def score_tech_coop_projects(count: int | None) -> float:
    """技术合作落地项目数评分。"""
    if count is None:
        return None
    if count >= 5:
        return 10
    elif count >= 3:
        return 8
    elif count >= 1:
        return 6
    else:
        return 2


def score_patent_geo_coverage(count: int | None) -> float:
    """专利布局地域覆盖度评分。"""
    if count is None:
        return None
    if count >= 5:
        return 10
    elif count >= 3:
        return 8
    elif count >= 1:
        return 6
    else:
        return 4


def score_core_tech_iteration(rate: float | None) -> float:
    """核心技术迭代速度评分。"""
    if rate is None:
        return None
    if rate >= 1.0:
        return 10
    elif rate >= 0.50:
        return 8
    elif rate >= 0.20:
        return 6
    else:
        return 4


# ── 技术模型维度计算 ────────────────────────────────────────────

def calculate_technology_scores(indicators: dict[str, Any]) -> dict[str, Any]:
    """计算技术评价模型各维度得分（总分 30 分）。"""

    scores = {
        "patent_count": score_patent_count(indicators.get("patent_count_percentile")),
        "invention_ratio": score_invention_ratio(indicators.get("invention_ratio")),
        "rd_staff_ratio": score_rd_staff_ratio(indicators.get("rd_staff_ratio")),
        "core_patent_count": score_core_patent_count(indicators.get("core_patent_count")),
        "patent_grant_rate": score_patent_grant_rate(indicators.get("patent_grant_rate")),
        "standard_participation": score_standard_participation(
            indicators.get("standard_count"),
            indicators.get("standard_level"),
        ),
        "tech_conversion_ratio": score_tech_conversion_ratio(indicators.get("tech_conversion_ratio")),
        "tech_coop_projects": score_tech_coop_projects(indicators.get("tech_coop_projects")),
        "patent_geo_coverage": score_patent_geo_coverage(indicators.get("patent_geo_count")),
        "core_tech_iteration": score_core_tech_iteration(indicators.get("core_tech_iteration_rate")),
    }

    # 维度得分 = Σ(indicator_score × 0.3)，各维度指标权重均为 30%
    # 满分自然得出：研发能力 3×10×0.3=9，壁垒 3×10×0.3=9，落地 2×10×0.3=6，布局 2×10×0.3=6
    dimensions = {}

    def _dim_score(keys: list[str], weight: float = 0.3) -> float:
        vals = [scores[k] for k in keys]
        valid = [v for v in vals if v is not None]
        avg = sum(valid) / len(valid) if valid else 5.0
        filled = [v if v is not None else avg for v in vals]
        return round(sum(s * weight for s in filled), 1)

    dimensions["rd_capability"] = _dim_score(
        ["patent_count", "invention_ratio", "rd_staff_ratio"],
    )
    dimensions["tech_barrier"] = _dim_score(
        ["core_patent_count", "patent_grant_rate", "standard_participation"],
    )
    dimensions["tech_landing"] = _dim_score(
        ["tech_conversion_ratio", "tech_coop_projects"],
    )
    dimensions["tech_layout"] = _dim_score(
        ["patent_geo_coverage", "core_tech_iteration"],
    )

    total = round(sum(dimensions.values()), 1)
    total = min(total, 30.0)

    missing_count = sum(1 for s in scores.values() if s is None)

    return {
        "indicator_scores": {k: v for k, v in scores.items() if v is not None},
        "dimension_scores": dimensions,
        "total_score": total,
        "missing_count": missing_count,
        "missing_rate": round(missing_count / len(scores), 2),
    }


# ── 集团合作赋分 ────────────────────────────────────────────────

COOPERATION_LEVELS: list[dict[str, Any]] = [
    {"level": "deep_holding", "label": "深度控股合作", "score": 10, "min_stake": 0.50},
    {"level": "strategic_ma", "label": "战略并购合作", "score": 8, "min_stake": 0.20},
    {"level": "deep_ecosystem", "label": "深度生态合作", "score_range": [6, 7]},
    {"level": "normal_ecosystem", "label": "普通生态合作", "score_range": [4, 5]},
    {"level": "potential", "label": "潜在合作企业", "score_range": [2, 3]},
    {"level": "none", "label": "无合作关系", "score": 0},
]


def calculate_cooperation_score(indicators: dict[str, Any]) -> dict[str, Any]:
    """计算集团合作赋分（总分 10 分）。"""
    level = indicators.get("cooperation_level", "none")
    stake_ratio = indicators.get("stake_ratio", 0)
    project_count = indicators.get("project_count", 0)
    cooperation_years = indicators.get("cooperation_years", 0)
    last_update_years = indicators.get("last_update_years", 0)

    # 计算基础分
    score = 0
    level_label = "无合作关系"

    if level == "deep_holding" or stake_ratio > 0.50:
        score = 10
        level_label = "深度控股合作"
    elif level == "strategic_ma" or 0.20 <= stake_ratio <= 0.50:
        score = 8
        level_label = "战略并购合作"
    elif level == "deep_ecosystem" or (project_count >= 3 or cooperation_years >= 2):
        score = 6 + min(1, max(0, (project_count - 3) * 0.5 + (cooperation_years - 2) * 0.25))
        score = round(min(score, 7), 1)
        level_label = "深度生态合作"
    elif level == "normal_ecosystem" or (1 <= project_count < 3):
        score = 4 + min(1, project_count * 0.5)
        score = round(min(score, 5), 1)
        level_label = "普通生态合作"
    elif level == "potential":
        score = 2 + min(1, project_count * 0.5)
        score = round(min(score, 3), 1)
        level_label = "潜在合作企业"
    else:
        score = 0
        level_label = "无合作关系"

    # 超过 3 年无更新，自动下调一级
    if last_update_years >= 3 and score > 0:
        original_score = score
        score = max(0, score - 2)
        level_label += "（已下调，超3年未更新）"
    else:
        original_score = score

    return {
        "cooperation_level": level_label,
        "score": score,
        "original_score": original_score,
        "adjusted": original_score != score,
        "details": {
            "stake_ratio": stake_ratio,
            "project_count": project_count,
            "cooperation_years": cooperation_years,
            "last_update_years": last_update_years,
        },
    }


# ── 综合得分计算 ────────────────────────────────────────────────

def calculate_total_score(
    enterprise_score: float,
    technology_score: float,
    cooperation_score: float,
    weights: dict[str, int] | None = None,
) -> dict[str, Any]:
    """计算综合得分。

    当 weights 不为默认值时，按自定义权重缩放各模型得分。
    """
    if weights is None:
        weights = {"enterprise": 60, "technology": 30, "cooperation": 10}

    # 缩放到自定义权重
    e_scaled = round(enterprise_score * weights["enterprise"] / 60, 1)
    t_scaled = round(technology_score * weights["technology"] / 30, 1)
    c_scaled = round(cooperation_score * weights["cooperation"] / 10, 1)

    total = round(e_scaled + t_scaled + c_scaled, 1)

    return {
        "enterprise_score": e_scaled,
        "technology_score": t_scaled,
        "cooperation_score": c_scaled,
        "total_score": total,
        "weights": weights,
    }


# ── CLI 入口 ────────────────────────────────────────────────────

def cmd_score_enterprise(args: argparse.Namespace) -> None:
    """企业评价模型评分。"""
    data = _load_json(args.data)
    results = []
    for company in data.get("companies", []):
        scores = calculate_enterprise_scores(company.get("indicators", {}))
        scores["company_name"] = company.get("name", "未知")
        scores["credit_code"] = company.get("credit_code", "")
        results.append(scores)

    output = {
        "track": data.get("track", ""),
        "model": "enterprise",
        "max_score": 60,
        "scored_at": datetime.now(timezone.utc).isoformat(),
        "results": sorted(results, key=lambda x: x["total_score"], reverse=True),
    }
    _save_json(args.output, output)
    print(f"✅ 企业评价完成，共 {len(results)} 家企业")


def cmd_score_technology(args: argparse.Namespace) -> None:
    """技术评价模型评分。"""
    data = _load_json(args.data)
    results = []
    for company in data.get("companies", []):
        scores = calculate_technology_scores(company.get("indicators", {}))
        scores["company_name"] = company.get("name", "未知")
        scores["credit_code"] = company.get("credit_code", "")
        results.append(scores)

    output = {
        "track": data.get("track", ""),
        "model": "technology",
        "max_score": 30,
        "scored_at": datetime.now(timezone.utc).isoformat(),
        "results": sorted(results, key=lambda x: x["total_score"], reverse=True),
    }
    _save_json(args.output, output)
    print(f"✅ 技术评价完成，共 {len(results)} 家企业")


def cmd_score_cooperation(args: argparse.Namespace) -> None:
    """集团合作赋分。"""
    data = _load_json(args.data)
    results = []
    for company in data.get("companies", []):
        scores = calculate_cooperation_score(company.get("indicators", {}))
        scores["company_name"] = company.get("name", "未知")
        scores["credit_code"] = company.get("credit_code", "")
        results.append(scores)

    output = {
        "model": "cooperation",
        "max_score": 10,
        "scored_at": datetime.now(timezone.utc).isoformat(),
        "results": sorted(results, key=lambda x: x["score"], reverse=True),
    }
    _save_json(args.output, output)
    print(f"✅ 集团合作赋分完成，共 {len(results)} 家企业")


def cmd_score_total(args: argparse.Namespace) -> None:
    """综合得分计算。"""
    enterprise_data = _load_json(args.enterprise)
    technology_data = _load_json(args.technology)
    cooperation_data = _load_json(args.cooperation)

    weights = None
    if args.weights:
        weights = json.loads(args.weights)

    # 按企业名称合并
    e_map = {r["company_name"]: r for r in enterprise_data.get("results", [])}
    t_map = {r["company_name"]: r for r in technology_data.get("results", [])}
    c_map = {r["company_name"]: r for r in cooperation_data.get("results", [])}

    all_names = set(e_map.keys()) | set(t_map.keys()) | set(c_map.keys())
    results = []

    for name in all_names:
        e_score = e_map.get(name, {}).get("total_score", 0)
        t_score = t_map.get(name, {}).get("total_score", 0)
        c_score = c_map.get(name, {}).get("score", 0)

        total = calculate_total_score(e_score, t_score, c_score, weights)
        total["company_name"] = name
        total["credit_code"] = (
            e_map.get(name, {}).get("credit_code", "")
            or t_map.get(name, {}).get("credit_code", "")
            or c_map.get(name, {}).get("credit_code", "")
        )

        # 保留各模型维度明细
        if name in e_map:
            total["enterprise_dimensions"] = e_map[name].get("dimension_scores", {})
        if name in t_map:
            total["technology_dimensions"] = t_map[name].get("dimension_scores", {})
        if name in c_map:
            total["cooperation_level"] = c_map[name].get("cooperation_level", "")

        total["missing_rate"] = max(
            e_map.get(name, {}).get("missing_rate", 0),
            t_map.get(name, {}).get("missing_rate", 0),
        )

        results.append(total)

    output = {
        "track": enterprise_data.get("track", ""),
        "model": "total",
        "max_score": sum((weights or {"enterprise": 60, "technology": 30, "cooperation": 10}).values()),
        "scored_at": datetime.now(timezone.utc).isoformat(),
        "weights": weights or {"enterprise": 60, "technology": 30, "cooperation": 10},
        "results": sorted(results, key=lambda x: x["total_score"], reverse=True),
    }
    _save_json(args.output, output)
    print(f"✅ 综合评分完成，共 {len(results)} 家企业")
    if results:
        print(f"   最高分: {results[0]['company_name']} ({results[0]['total_score']} 分)")


# ── 工具函数 ────────────────────────────────────────────────────

def _load_json(path: str) -> dict[str, Any]:
    """加载 JSON 文件。"""
    p = Path(path)
    if not p.exists():
        print(f"文件不存在: {path}")
        sys.exit(1)
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def _save_json(path: str, data: dict[str, Any]) -> None:
    """保存 JSON 文件。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def main() -> None:
    """命令行入口。"""
    parser = argparse.ArgumentParser(description="投资标的定量评分工具")
    subparsers = parser.add_subparsers(dest="command", help="评分命令")

    # score-enterprise
    p_ent = subparsers.add_parser("score-enterprise", help="企业评价模型评分")
    p_ent.add_argument("--data", required=True, help="企业数据 JSON 文件")
    p_ent.add_argument("--track", default="", help="赛道名称")
    p_ent.add_argument("--output", required=True, help="输出文件路径")
    p_ent.set_defaults(func=cmd_score_enterprise)

    # score-technology
    p_tech = subparsers.add_parser("score-technology", help="技术评价模型评分")
    p_tech.add_argument("--data", required=True, help="技术数据 JSON 文件")
    p_tech.add_argument("--track", default="", help="赛道名称")
    p_tech.add_argument("--output", required=True, help="输出文件路径")
    p_tech.set_defaults(func=cmd_score_technology)

    # score-cooperation
    p_coop = subparsers.add_parser("score-cooperation", help="集团合作赋分")
    p_coop.add_argument("--data", required=True, help="合作数据 JSON 文件")
    p_coop.add_argument("--output", required=True, help="输出文件路径")
    p_coop.set_defaults(func=cmd_score_cooperation)

    # score-total
    p_total = subparsers.add_parser("score-total", help="综合得分计算")
    p_total.add_argument("--enterprise", required=True, help="企业评分 JSON")
    p_total.add_argument("--technology", required=True, help="技术评分 JSON")
    p_total.add_argument("--cooperation", required=True, help="合作赋分 JSON")
    p_total.add_argument("--weights", default=None, help="自定义权重 JSON 字符串")
    p_total.add_argument("--output", required=True, help="输出文件路径")
    p_total.set_defaults(func=cmd_score_total)

    args = parser.parse_args()
    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(1)
    args.func(args)


if __name__ == "__main__":
    main()
