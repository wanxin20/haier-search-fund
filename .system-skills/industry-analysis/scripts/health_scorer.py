"""细分产业健康度量化评分工具 — 六维度打分、加权计算、五级分级。

使用方式：
    python health_scorer.py --data dimensions.json --output scorecard.json

输入 JSON 格式（dimensions.json）：
{
    "target": "植入式电极",
    "dimensions": {
        "market": {"market_size": 25, "cagr": 20, "penetration": 15, "ceiling": 20},
        "competition": {"cr5": 20, "price_war": 25, "differentiation": 20, "entry_barrier": 25},
        "technology": {"patents": 15, "rd_ratio": 20, "tech_cycle": 20, "localization": 10},
        "policy": {"support": 25, "regulation": 20, "subsidy_risk": 20, "intl_policy": 15},
        "supply_chain": {"material_conc": 15, "import_dep": 10, "alternative": 15, "inventory": 20},
        "esg": {"environment": 25, "social": 25, "governance": 25}
    }
}
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


# ── 权重配置 ──────────────────────────────────────────────────

DIMENSION_WEIGHTS: dict[str, float] = {
    "market": 0.20,       # 市场规模与增速
    "competition": 0.20,  # 竞争格局
    "technology": 0.15,   # 技术壁垒
    "policy": 0.15,       # 政策环境
    "supply_chain": 0.15, # 供应链稳定性
    "esg": 0.15,          # ESG 合规
}

DIMENSION_NAMES: dict[str, str] = {
    "market": "市场规模与增速",
    "competition": "竞争格局",
    "technology": "技术壁垒",
    "policy": "政策环境",
    "supply_chain": "供应链稳定性",
    "esg": "ESG 合规",
}

# ── 预警阈值 ──────────────────────────────────────────────────

HIGH_RISK_THRESHOLD = 40
CONCERN_THRESHOLD = 55
DUAL_LOW_THRESHOLD = 50
ESG_VETO_THRESHOLD = 30


# ── 五级分级标准 ──────────────────────────────────────────────

HEALTH_LEVELS: list[dict[str, Any]] = [
    {
        "level": 1,
        "name": "优秀",
        "min_score": 85,
        "description": "产业基本面优异，六维度均衡发展，投资价值高",
        "action": "重点关注，积极布局",
    },
    {
        "level": 2,
        "name": "良好",
        "min_score": 70,
        "description": "整体健康，存在 1-2 个维度的改善空间",
        "action": "选择性布局，关注弱项改善进展",
    },
    {
        "level": 3,
        "name": "一般",
        "min_score": 55,
        "description": "存在明显短板，部分维度风险偏高",
        "action": "深入调研后决策，需关注风险对冲",
    },
    {
        "level": 4,
        "name": "需关注",
        "min_score": 40,
        "description": "多维度风险叠加，产业面临较大不确定性",
        "action": "持续监控，暂缓新增投资",
    },
    {
        "level": 5,
        "name": "高风险",
        "min_score": 0,
        "description": "产业面临重大结构性风险或系统性危机",
        "action": "规避或退出，已有持仓制定退出计划",
    },
]


# ── 评分计算 ──────────────────────────────────────────────────

def calculate_dimension_score(sub_scores: dict[str, int | float]) -> float:
    """计算单个维度的总分（子项求和，上限 100）。"""
    total = sum(sub_scores.values())
    return min(total, 100.0)


def calculate_total_score(dimension_scores: dict[str, float]) -> float:
    """按权重计算加权总分。"""
    total = 0.0
    for dim, score in dimension_scores.items():
        weight = DIMENSION_WEIGHTS.get(dim, 0)
        total += score * weight
    return round(total, 1)


def determine_health_level(total_score: float) -> dict[str, Any]:
    """根据总分确定健康等级。"""
    for level in HEALTH_LEVELS:
        if total_score >= level["min_score"]:
            return level
    return HEALTH_LEVELS[-1]


# ── 预警机制 ──────────────────────────────────────────────────

def generate_warnings(dimension_scores: dict[str, float]) -> list[dict[str, Any]]:
    """生成单维度预警与组合预警。"""
    warnings: list[dict[str, Any]] = []

    # 单维度预警
    for dim, score in dimension_scores.items():
        dim_name = DIMENSION_NAMES.get(dim, dim)
        if score < HIGH_RISK_THRESHOLD:
            warnings.append({
                "type": "high_risk",
                "alert_level": "🔴",
                "dimension": dim_name,
                "score": score,
                "message": f"{dim_name} 得分 {score}，存在高风险",
            })
        elif score < CONCERN_THRESHOLD:
            warnings.append({
                "type": "concern",
                "alert_level": "🟡",
                "dimension": dim_name,
                "score": score,
                "message": f"{dim_name} 得分 {score}，需关注",
            })

    # 组合预警：双低预警（任意 2 个维度同时 < DUAL_LOW_THRESHOLD）
    low_dims = [dim for dim, s in dimension_scores.items() if s < DUAL_LOW_THRESHOLD]
    if len(low_dims) >= 2:
        dim_names = "、".join(DIMENSION_NAMES.get(d, d) for d in low_dims)
        warnings.append({
            "type": "combined_low",
            "alert_level": "🔴",
            "dimension": "组合",
            "score": None,
            "message": f"双低预警：{dim_names} 同时低于 {DUAL_LOW_THRESHOLD} 分，建议整体等级下调一级",
        })

    # ESG 一票否决
    esg_score = dimension_scores.get("esg")
    if esg_score is not None and esg_score < ESG_VETO_THRESHOLD:
        warnings.append({
            "type": "esg_veto",
            "alert_level": "🔴",
            "dimension": "ESG 合规",
            "score": esg_score,
            "message": f"ESG 一票否决：ESG 得分 {esg_score}（< {ESG_VETO_THRESHOLD}），整体等级直接降为四级或五级",
        })

    return warnings


# ── 评分卡生成 ──────────────────────────────────────────────────

def generate_scorecard(data: dict[str, Any]) -> dict[str, Any]:
    """生成完整的健康度评分卡。

    参数:
        data: 包含 target（评估对象名称）和 dimensions（各维度子项得分）的字典

    返回:
        评分卡字典，包含维度得分、总分、等级、预警信息
    """
    target = data.get("target", "未知")
    dimensions = data.get("dimensions", {})

    # 计算各维度得分
    dimension_scores: dict[str, float] = {}
    dimension_details: list[dict[str, Any]] = []

    for dim_key, sub_scores in dimensions.items():
        score = calculate_dimension_score(sub_scores)
        dimension_scores[dim_key] = score

        # 复用 determine_health_level 确定单维度评级
        dim_level = determine_health_level(score)

        dimension_details.append({
            "dimension": DIMENSION_NAMES.get(dim_key, dim_key),
            "weight": f"{DIMENSION_WEIGHTS.get(dim_key, 0) * 100:.0f}%",
            "score": score,
            "rating": dim_level["name"],
            "sub_scores": sub_scores,
        })

    # 计算总分与等级
    total_score = calculate_total_score(dimension_scores)
    health_level = determine_health_level(total_score)

    # 生成预警
    warnings = generate_warnings(dimension_scores)

    # ESG 一票否决：缺失 ESG 维度默认为 0（安全侧），防止静默跳过否决机制
    esg_score = dimension_scores.get("esg", 0)
    adjusted_level = health_level
    if esg_score < ESG_VETO_THRESHOLD and health_level["level"] < 4:
        adjusted_level = HEALTH_LEVELS[3]  # 降为四级

    # 双低预警：等级下调一级（复用 warnings 中已计算的 low_dims 结果）
    low_count = sum(1 for s in dimension_scores.values() if s < DUAL_LOW_THRESHOLD)
    if low_count >= 2 and adjusted_level["level"] < 5:
        idx = min(adjusted_level["level"], 4)  # 下调一级，最低五级
        adjusted_level = HEALTH_LEVELS[idx]

    scorecard: dict[str, Any] = {
        "target": target,
        "total_score": total_score,
        "health_level": adjusted_level["level"],
        "health_name": adjusted_level["name"],
        "level_description": adjusted_level["description"],
        "action_suggestion": adjusted_level["action"],
        "dimension_details": dimension_details,
        "warnings": warnings,
        "original_level": health_level["level"],
        "adjusted": adjusted_level["level"] != health_level["level"],
    }

    return scorecard


# ── CLI 入口 ──────────────────────────────────────────────────

def main() -> None:
    """命令行入口。"""
    parser = argparse.ArgumentParser(description="细分产业健康度量化评分工具")
    parser.add_argument("--data", required=True, help="维度数据 JSON 文件路径")
    parser.add_argument("--output", required=True, help="评分卡输出 JSON 文件路径")

    args = parser.parse_args()

    data_path = Path(args.data)
    if not data_path.exists():
        print(f"文件不存在: {args.data}")
        sys.exit(1)

    with open(data_path, encoding="utf-8") as f:
        data = json.load(f)

    scorecard = generate_scorecard(data)

    output_path = Path(args.output)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(scorecard, f, ensure_ascii=False, indent=2)

    print(f"✅ 评分卡已生成: {output_path}")
    print(f"   评估对象: {scorecard['target']}")
    print(f"   加权总分: {scorecard['total_score']}")
    print(f"   健康等级: {scorecard['health_name']}（{scorecard['health_level']}级）")

    if scorecard["adjusted"]:
        print(f"   ⚠️ 等级已从 {scorecard['original_level']} 级调整为 {scorecard['health_level']} 级")

    if scorecard["warnings"]:
        print(f"   预警数量: {len(scorecard['warnings'])}")
        for w in scorecard["warnings"]:
            print(f"   {w['alert_level']} {w['message']}")


if __name__ == "__main__":
    main()
