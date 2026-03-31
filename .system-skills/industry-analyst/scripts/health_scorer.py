#!/usr/bin/env python3
"""产业健康度评分脚本 — 六维量化评分与健康分级。"""

from __future__ import annotations

import sys
import json
from typing import Any


# ── 健康等级定义 ──────────────────────────────────────────────
HEALTH_GRADES = [
    {"grade": "A", "min": 80, "max": 100, "label": "优秀", "color": "#52c41a", "advice": "重点关注，积极布局"},
    {"grade": "B", "min": 65, "max": 79, "label": "良好", "color": "#1890ff", "advice": "值得关注，选择性布局"},
    {"grade": "C", "min": 50, "max": 64, "label": "一般", "color": "#faad14", "advice": "保持观察，谨慎布局"},
    {"grade": "D", "min": 35, "max": 49, "label": "预警", "color": "#fa8c16", "advice": "风险上升，控制敞口"},
    {"grade": "E", "min": 0, "max": 34, "label": "危险", "color": "#ff4d4f", "advice": "高风险，建议回避"},
]

# ── 六大维度权重 ──────────────────────────────────────────────
DIMENSION_WEIGHTS = {
    "市场规模": 0.20,
    "增长速度": 0.20,
    "竞争格局": 0.15,
    "技术成熟度": 0.15,
    "政策支持度": 0.15,
    "资本活跃度": 0.15,
}

# ── 各维度子指标权重 ──────────────────────────────────────────
SUB_INDICATOR_WEIGHTS = {
    "市场规模": {
        "当前市场规模": 0.30,
        "可预期市场规模": 0.25,
        "渗透率": 0.25,
        "市场集中度": 0.20,
    },
    "增长速度": {
        "营收增速": 0.30,
        "产量增速": 0.25,
        "需求端增速": 0.25,
        "增速趋势": 0.20,
    },
    "竞争格局": {
        "行业壁垒高度": 0.30,
        "新进入者数量": 0.25,
        "价格竞争烈度": 0.25,
        "龙头稳定性": 0.20,
    },
    "技术成熟度": {
        "技术路线清晰度": 0.30,
        "专利活跃度": 0.25,
        "研发投入强度": 0.25,
        "良率效率水平": 0.20,
    },
    "政策支持度": {
        "国家级政策数量": 0.30,
        "补贴税收优惠": 0.25,
        "产业规划地位": 0.25,
        "地方配套力度": 0.20,
    },
    "资本活跃度": {
        "融资事件频次": 0.30,
        "融资金额规模": 0.25,
        "投资机构质量": 0.25,
        "IPO并购活跃度": 0.20,
    },
}


DIMENSION_DROP_ALERT_THRESHOLD = 15
GRADE_DROP_ALERT_LEVELS = 2


def get_health_grade(score: float) -> dict[str, Any]:
    """根据综合评分返回健康等级信息。"""
    for grade_info in HEALTH_GRADES:
        if grade_info["min"] <= score <= grade_info["max"]:
            return grade_info
    return HEALTH_GRADES[-1]


def calculate_dimension_score(dimension: str, sub_scores: dict[str, float]) -> float:
    """计算单个维度的加权得分。

    Args:
        dimension: 维度名称
        sub_scores: 子指标名称→分数(0-100)的映射
    """
    weights = SUB_INDICATOR_WEIGHTS.get(dimension, {})
    total = 0.0
    for indicator, weight in weights.items():
        score = sub_scores.get(indicator, 0.0)
        total += weight * max(0, min(100, score))
    return round(total, 1)


def calculate_overall_score(dimension_scores: dict[str, float]) -> float:
    """计算六维加权综合评分。

    Args:
        dimension_scores: 维度名称→维度得分(0-100)的映射
    """
    total = 0.0
    for dimension, weight in DIMENSION_WEIGHTS.items():
        score = dimension_scores.get(dimension, 0.0)
        total += weight * score
    return round(total, 1)


def check_alerts(
    current_scores: dict[str, float],
    previous_scores: dict[str, float] | None = None,
    *,
    current_overall: float | None = None,
) -> list[dict[str, Any]]:
    """检查预警触发条件。

    Args:
        current_scores: 当前各维度得分
        previous_scores: 上期各维度得分（可选）
        current_overall: 已计算的当前综合评分（避免重复计算）
    """
    alerts: list[dict[str, Any]] = []

    if previous_scores:
        if current_overall is None:
            current_overall = calculate_overall_score(current_scores)
        previous_overall = calculate_overall_score(previous_scores)
        current_grade = get_health_grade(current_overall)
        previous_grade = get_health_grade(previous_overall)

        grade_order = [g["grade"] for g in HEALTH_GRADES]
        current_idx = grade_order.index(current_grade["grade"])
        previous_idx = grade_order.index(previous_grade["grade"])
        if current_idx - previous_idx >= GRADE_DROP_ALERT_LEVELS:
            alerts.append({
                "type": "grade_downgrade",
                "severity": "critical",
                "message": f"健康等级从{previous_grade['grade']}降至{current_grade['grade']}",
            })

        for dim in DIMENSION_WEIGHTS:
            curr = current_scores.get(dim, 0)
            prev = previous_scores.get(dim, 0)
            if prev - curr > DIMENSION_DROP_ALERT_THRESHOLD:
                alerts.append({
                    "type": "dimension_deterioration",
                    "severity": "warning",
                    "message": f"{dim}得分下降{prev - curr:.1f}分",
                    "dimension": dim,
                })

    return alerts


def evaluate(input_data: dict[str, Any]) -> dict[str, Any]:
    """执行完整的健康评估。

    Args:
        input_data: 包含 industry_name, dimensions (各维度子指标分数),
                    previous_scores (可选, 上期维度得分) 的字典
    """
    industry_name = input_data.get("industry_name", "未知产业")
    dimensions_input = input_data.get("dimensions", {})
    previous_scores = input_data.get("previous_scores", None)

    # 计算各维度得分
    dimension_scores: dict[str, float] = {}
    dimension_details: list[dict] = []

    for dim_name, weight in DIMENSION_WEIGHTS.items():
        sub_scores = dimensions_input.get(dim_name, {})
        dim_score = calculate_dimension_score(dim_name, sub_scores)
        dimension_scores[dim_name] = dim_score
        dimension_details.append({
            "name": dim_name,
            "weight": weight,
            "score": dim_score,
            "sub_indicators": [
                {"name": k, "score": v}
                for k, v in sub_scores.items()
            ],
        })

    # 计算综合评分
    overall_score = calculate_overall_score(dimension_scores)
    grade_info = get_health_grade(overall_score)

    # 检查预警
    alerts = check_alerts(dimension_scores, previous_scores, current_overall=overall_score)

    radar_data = {
        "labels": list(DIMENSION_WEIGHTS.keys()),
        "values": [dimension_scores[d] for d in DIMENSION_WEIGHTS],
    }

    result = {
        "industry_name": industry_name,
        "overall_score": overall_score,
        "health_grade": grade_info["grade"],
        "health_label": grade_info["label"],
        "health_color": grade_info["color"],
        "advice": grade_info["advice"],
        "dimensions": dimension_details,
        "radar_chart_data": radar_data,
        "risk_alerts": alerts,
    }

    return result


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(
            "用法: python health_scorer.py <input.json>\n"
            "输入 JSON 格式:\n"
            '  {"industry_name": "光伏", "dimensions": {"市场规模": {"当前市场规模": 95, ...}, ...}}',
            file=sys.stderr,
        )
        sys.exit(1)

    with open(sys.argv[1], encoding="utf-8") as f:
        input_data = json.load(f)

    result = evaluate(input_data)
    print(json.dumps(result, ensure_ascii=False, indent=2))
