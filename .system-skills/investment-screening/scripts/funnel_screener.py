"""漏斗式标的分层筛选工具 — 初筛(门槛过滤) + 复筛(综合评分排序)。

使用方式：
    # 初筛：量化门槛筛选
    python funnel_screener.py initial --data total_scores.json --threshold 70 --output initial_result.json

    # 复筛：综合评分排序 + 筛选
    python funnel_screener.py advanced --data initial_result.json --score-threshold 80 --tech-threshold 10 --output advanced_result.json
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


# ── 默认一票否决指标 ────────────────────────────────────────────

DEFAULT_VETO_RULES: list[dict[str, Any]] = [
    {
        "indicator": "business_status",
        "threshold": 0,
        "operator": "==",
        "label": "经营状态异常（列入异常名录/清算）",
    },
    {
        "indicator": "admin_penalty",
        "threshold": 0,
        "operator": "==",
        "label": "重大行政处罚（2次及以上/重大处罚）",
    },
    {
        "indicator": "litigation",
        "threshold": 0,
        "operator": "==",
        "label": "重大司法涉诉（2次及以上/刑事涉诉）",
    },
]

# ── 赛道门槛指标 ────────────────────────────────────────────────

TRACK_THRESHOLDS: dict[str, list[dict[str, Any]]] = {
    "high_growth": [
        {"indicator": "revenue_growth", "threshold": 6, "operator": ">=", "label": "营收增长率未达标（<10%）"},
    ],
    "hard_tech": [
        {"indicator": "rd_ratio", "threshold": 6, "operator": ">=", "label": "研发投入占比未达标（<5%）"},
    ],
    "mature": [
        {"indicator": "revenue_scale", "threshold": 4, "operator": ">=", "label": "营收规模未达标（赛道后50%）"},
    ],
}


# ── 初筛 ────────────────────────────────────────────────────────

def initial_screening(
    companies: list[dict[str, Any]],
    veto_rules: list[dict[str, Any]] | None = None,
    track_type: str | None = None,
    max_missing_rate: float = 0.3,
) -> dict[str, Any]:
    """一级漏斗：初筛 — 量化门槛筛选，淘汰基础不达标企业。

    参数:
        companies: 企业综合评分数据列表
        veto_rules: 一票否决规则（默认使用 DEFAULT_VETO_RULES）
        track_type: 赛道类型（high_growth/hard_tech/mature），用于加载赛道门槛
        max_missing_rate: 最大数据缺失率

    返回:
        筛选结果字典，包含通过/淘汰企业及统计摘要
    """
    if veto_rules is None:
        veto_rules = DEFAULT_VETO_RULES

    # 加载赛道门槛
    track_rules = TRACK_THRESHOLDS.get(track_type, []) if track_type else []

    passed: list[dict[str, Any]] = []
    eliminated: list[dict[str, Any]] = []
    elimination_reasons: dict[str, int] = {}

    for company in companies:
        reasons: list[str] = []
        indicator_scores = {}

        # 合并企业模型和技术模型的指标得分
        if "enterprise_dimensions" in company:
            indicator_scores.update(company.get("enterprise_dimensions", {}))
        if "technology_dimensions" in company:
            indicator_scores.update(company.get("technology_dimensions", {}))

        # 从原始指标得分中提取（如果存在）
        if "indicator_scores" in company:
            indicator_scores.update(company["indicator_scores"])

        # 一票否决检查
        for rule in veto_rules:
            ind = rule["indicator"]
            threshold = rule["threshold"]
            op = rule.get("operator", "==")
            score = indicator_scores.get(ind)

            if score is not None:
                if op == "==" and score == threshold:
                    reasons.append(f"一票否决：{rule['label']}")
                elif op == ">=" and score >= threshold:
                    reasons.append(f"一票否决：{rule['label']}")
                elif op == "<=" and score <= threshold:
                    reasons.append(f"一票否决：{rule['label']}")

        # 赛道门槛检查
        for rule in track_rules:
            ind = rule["indicator"]
            threshold = rule["threshold"]
            op = rule.get("operator", ">=")
            score = indicator_scores.get(ind)

            if score is not None:
                if op == ">=" and score < threshold:
                    reasons.append(f"赛道门槛：{rule['label']}")
                elif op == "<=" and score > threshold:
                    reasons.append(f"赛道门槛：{rule['label']}")

        # 数据缺失率检查
        missing_rate = company.get("missing_rate", 0)
        if missing_rate > max_missing_rate:
            reasons.append(f"数据缺失率过高（{missing_rate:.0%} > {max_missing_rate:.0%}）")

        if reasons:
            company_result = {**company, "elimination_reasons": reasons}
            eliminated.append(company_result)
            for reason in reasons:
                # 提取主分类
                category = reason.split("：")[0] if "：" in reason else reason
                elimination_reasons[category] = elimination_reasons.get(category, 0) + 1
        else:
            passed.append(company)

    total = len(companies)
    pass_count = len(passed)
    eliminate_count = len(eliminated)

    return {
        "stage": "initial_screening",
        "total_companies": total,
        "passed_count": pass_count,
        "eliminated_count": eliminate_count,
        "pass_rate": round(pass_count / total * 100, 1) if total > 0 else 0,
        "elimination_summary": elimination_reasons,
        "passed": sorted(passed, key=lambda x: x.get("total_score", 0), reverse=True),
        "eliminated": eliminated,
    }


# ── 复筛 ────────────────────────────────────────────────────────

def advanced_screening(
    companies: list[dict[str, Any]],
    score_threshold: float = 80,
    tech_threshold: float = 10,
    sort_weights: dict[str, float] | None = None,
    dimension_minimums: dict[str, float] | None = None,
    scarcity_bonus_companies: list[str] | None = None,
    scarcity_bonus_score: float = 5,
) -> dict[str, Any]:
    """二级漏斗：复筛 — 综合评分排序，淘汰低评分企业。

    参数:
        companies: 初筛通过企业列表
        score_threshold: 综合得分最低阈值
        tech_threshold: 技术模型得分最低阈值
        sort_weights: 排序权重配置
        dimension_minimums: 单维度最低分要求
        scarcity_bonus_companies: 赛道稀缺性加分企业名称列表
        scarcity_bonus_score: 稀缺性加分分值

    返回:
        筛选结果字典
    """
    if sort_weights is None:
        sort_weights = {"total_score": 0.7, "growth_potential": 0.15, "tech_barrier": 0.15}
    if dimension_minimums is None:
        dimension_minimums = {}
    if scarcity_bonus_companies is None:
        scarcity_bonus_companies = []

    passed: list[dict[str, Any]] = []
    eliminated: list[dict[str, Any]] = []
    elimination_reasons: dict[str, int] = {}

    for company in companies:
        reasons: list[str] = []
        total_score = company.get("total_score", 0)
        tech_score = company.get("technology_score", 0)

        # 赛道稀缺性加分
        is_scarce = company.get("company_name", "") in scarcity_bonus_companies
        if is_scarce:
            total_score += scarcity_bonus_score
            company = {**company, "scarcity_bonus": scarcity_bonus_score, "adjusted_total_score": total_score}

        # 综合得分阈值
        if total_score < score_threshold:
            reasons.append(f"综合得分不足（{total_score} < {score_threshold}）")

        # 技术模型得分阈值
        if tech_score < tech_threshold:
            reasons.append(f"技术得分不足（{tech_score} < {tech_threshold}）")

        # 单维度最低分检查
        enterprise_dims = company.get("enterprise_dimensions", {})
        technology_dims = company.get("technology_dimensions", {})
        all_dims = {**enterprise_dims, **technology_dims}

        for dim_name, min_score in dimension_minimums.items():
            dim_score = all_dims.get(dim_name, 0)
            if dim_score < min_score:
                reasons.append(f"{dim_name} 维度不足（{dim_score} < {min_score}）")

        if reasons:
            company_result = {**company, "elimination_reasons": reasons}
            eliminated.append(company_result)
            for reason in reasons:
                category = reason.split("（")[0] if "（" in reason else reason
                elimination_reasons[category] = elimination_reasons.get(category, 0) + 1
        else:
            passed.append(company)

    # 按排序权重计算排序分
    for company in passed:
        sort_score = 0
        for key, weight in sort_weights.items():
            if key == "total_score":
                sort_score += company.get("adjusted_total_score", company.get("total_score", 0)) * weight
            else:
                # 从维度得分中查找
                enterprise_dims = company.get("enterprise_dimensions", {})
                technology_dims = company.get("technology_dimensions", {})
                dim_score = enterprise_dims.get(key, technology_dims.get(key, 0))
                sort_score += dim_score * weight
        company["sort_score"] = round(sort_score, 2)

    # 排序
    passed.sort(key=lambda x: x.get("sort_score", 0), reverse=True)

    # 添加排名
    for i, company in enumerate(passed, 1):
        company["rank"] = i

    total = len(companies)
    pass_count = len(passed)

    return {
        "stage": "advanced_screening",
        "input_count": total,
        "passed_count": pass_count,
        "eliminated_count": len(eliminated),
        "pass_rate": round(pass_count / total * 100, 1) if total > 0 else 0,
        "score_threshold": score_threshold,
        "tech_threshold": tech_threshold,
        "sort_weights": sort_weights,
        "elimination_summary": elimination_reasons,
        "passed": passed,
        "eliminated": eliminated,
    }


# ── CLI 入口 ────────────────────────────────────────────────────

def cmd_initial(args: argparse.Namespace) -> None:
    """执行初筛。"""
    data = _load_json(args.data)
    companies = data.get("results", [])

    veto_rules = None
    if args.veto_rules:
        veto_rules = _load_json(args.veto_rules)

    result = initial_screening(
        companies=companies,
        veto_rules=veto_rules,
        track_type=args.track_type if hasattr(args, "track_type") else None,
        max_missing_rate=args.max_missing_rate if hasattr(args, "max_missing_rate") else 0.3,
    )

    # 附加元信息
    result["track"] = data.get("track", "")
    result["screened_at"] = datetime.now(timezone.utc).isoformat()

    _save_json(args.output, result)

    print(f"✅ 初筛完成")
    print(f"   企业池总数: {result['total_companies']} 家")
    print(f"   初筛通过: {result['passed_count']} 家（留存率 {result['pass_rate']}%）")
    print(f"   初筛淘汰: {result['eliminated_count']} 家")
    if result["elimination_summary"]:
        print(f"   淘汰原因分布:")
        for reason, count in result["elimination_summary"].items():
            print(f"     - {reason}: {count} 家")


def cmd_advanced(args: argparse.Namespace) -> None:
    """执行复筛。"""
    data = _load_json(args.data)
    companies = data.get("passed", [])

    scarcity_companies = []
    if args.scarcity_companies:
        scarcity_companies = json.loads(args.scarcity_companies)

    sort_weights = None
    if args.sort_weights:
        sort_weights = json.loads(args.sort_weights)

    dimension_minimums = {}
    if args.dimension_minimums:
        dimension_minimums = json.loads(args.dimension_minimums)

    result = advanced_screening(
        companies=companies,
        score_threshold=args.score_threshold,
        tech_threshold=args.tech_threshold,
        sort_weights=sort_weights,
        dimension_minimums=dimension_minimums,
        scarcity_bonus_companies=scarcity_companies,
        scarcity_bonus_score=args.scarcity_bonus if hasattr(args, "scarcity_bonus") else 5,
    )

    # 附加元信息与初筛统计
    result["track"] = data.get("track", "")
    result["initial_total"] = data.get("total_companies", 0)
    result["initial_passed"] = data.get("passed_count", 0)
    result["screened_at"] = datetime.now(timezone.utc).isoformat()

    _save_json(args.output, result)

    print(f"✅ 复筛完成")
    print(f"   复筛输入: {result['input_count']} 家")
    print(f"   复筛通过: {result['passed_count']} 家（留存率 {result['pass_rate']}%）")
    print(f"   复筛淘汰: {result['eliminated_count']} 家")
    if result["passed"]:
        top = result["passed"][0]
        print(f"   TOP1: {top.get('company_name', '未知')} ({top.get('total_score', 0)} 分)")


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
    parser = argparse.ArgumentParser(description="漏斗式标的分层筛选工具")
    subparsers = parser.add_subparsers(dest="command", help="筛选命令")

    # initial
    p_init = subparsers.add_parser("initial", help="初筛：量化门槛筛选")
    p_init.add_argument("--data", required=True, help="综合评分数据 JSON")
    p_init.add_argument("--threshold", type=float, default=70, help="初筛综合分阈值")
    p_init.add_argument("--veto-rules", default=None, help="自定义一票否决规则 JSON")
    p_init.add_argument("--track-type", default=None, help="赛道类型(high_growth/hard_tech/mature)")
    p_init.add_argument("--max-missing-rate", type=float, default=0.3, help="最大数据缺失率")
    p_init.add_argument("--output", required=True, help="输出文件路径")
    p_init.set_defaults(func=cmd_initial)

    # advanced
    p_adv = subparsers.add_parser("advanced", help="复筛：综合评分排序")
    p_adv.add_argument("--data", required=True, help="初筛结果 JSON")
    p_adv.add_argument("--score-threshold", type=float, default=80, help="综合得分最低阈值")
    p_adv.add_argument("--tech-threshold", type=float, default=10, help="技术得分最低阈值")
    p_adv.add_argument("--sort-weights", default=None, help="排序权重 JSON 字符串")
    p_adv.add_argument("--dimension-minimums", default=None, help="维度最低分 JSON 字符串")
    p_adv.add_argument("--scarcity-companies", default=None, help="稀缺性加分企业名称列表 JSON")
    p_adv.add_argument("--scarcity-bonus", type=float, default=5, help="稀缺性加分分值")
    p_adv.add_argument("--output", required=True, help="输出文件路径")
    p_adv.set_defaults(func=cmd_advanced)

    args = parser.parse_args()
    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(1)
    args.func(args)


if __name__ == "__main__":
    main()
