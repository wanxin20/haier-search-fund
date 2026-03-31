#!/usr/bin/env python3
"""评分引擎脚本 — 读取模型配置，计算各维度分数。"""

from __future__ import annotations

import sys
import json
from typing import Any


# ── 默认模型配置 ──────────────────────────────────────────────

DEFAULT_MODULE_WEIGHTS = {
    "企业评价": 60,
    "技术评价": 30,
    "集团合作": 10,
}

DEFAULT_ENTERPRISE_DIMS = {
    "财务健康度": {"max_score": 15, "indicators": {
        "营收规模": {"max": 4, "method": "log_step"},
        "营收增速": {"max": 4, "method": "linear", "full": 50, "zero": 0},
        "净利润率": {"max": 4, "method": "linear", "full": 20, "zero": 0},
        "经营现金流": {"max": 3, "method": "step"},
    }},
    "市场地位": {"max_score": 12, "indicators": {
        "市占率": {"max": 4, "method": "step"},
        "品牌影响力": {"max": 3, "method": "qualitative"},
        "客户集中度": {"max": 3, "method": "reverse_linear", "full": 40, "zero": 80},
        "客户质量": {"max": 2, "method": "qualitative"},
    }},
    "团队与治理": {"max_score": 10, "indicators": {
        "创始人背景": {"max": 4, "method": "qualitative"},
        "核心团队稳定性": {"max": 3, "method": "step"},
        "股权结构合理性": {"max": 3, "method": "qualitative"},
    }},
    "商业模式": {"max_score": 10, "indicators": {
        "盈利模式清晰度": {"max": 4, "method": "qualitative"},
        "可复制性": {"max": 3, "method": "qualitative"},
        "护城河深度": {"max": 3, "method": "qualitative"},
    }},
    "成长潜力": {"max_score": 8, "indicators": {
        "订单增速": {"max": 3, "method": "linear", "full": 50, "zero": 0},
        "新客户拓展": {"max": 3, "method": "qualitative"},
        "产能扩张规划": {"max": 2, "method": "qualitative"},
    }},
    "合规与风险": {"max_score": 5, "indicators": {
        "法律纠纷": {"max": 2, "method": "reverse_step"},
        "环保合规": {"max": 1.5, "method": "switch"},
        "关联交易风险": {"max": 1.5, "method": "switch"},
    }},
}

DEFAULT_TECH_DIMS = {
    "技术先进性": {"max_score": 10, "indicators": {
        "技术代际水平": {"max": 5, "method": "step"},
        "核心性能参数": {"max": 5, "method": "step"},
    }},
    "知识产权": {"max_score": 8, "indicators": {
        "专利数量与质量": {"max": 5, "method": "step"},
        "核心技术自主可控": {"max": 3, "method": "linear", "full": 100, "zero": 0},
    }},
    "研发能力": {"max_score": 7, "indicators": {
        "研发投入占比": {"max": 3, "method": "linear", "full": 15, "zero": 3},
        "研发团队规模": {"max": 2, "method": "linear", "full": 30, "zero": 5},
        "产学研合作": {"max": 2, "method": "qualitative"},
    }},
    "技术壁垒": {"max_score": 5, "indicators": {
        "可替代性": {"max": 2, "method": "qualitative"},
        "技术迭代风险": {"max": 1.5, "method": "qualitative"},
        "量产难度": {"max": 1.5, "method": "step"},
    }},
}

DEFAULT_GROUP_DIMS = {
    "业务协同度": {"max_score": 4, "indicators": {
        "协同评分": {"max": 4, "method": "step"},
    }},
    "合作历史": {"max_score": 3, "indicators": {
        "合作评分": {"max": 3, "method": "step"},
    }},
    "战略匹配度": {"max_score": 3, "indicators": {
        "匹配评分": {"max": 3, "method": "step"},
    }},
}

# ── 分层阈值 ──────────────────────────────────────────────────

DEFAULT_TIER_THRESHOLDS = {
    "recommended": {"min_score": 75, "label": "推荐", "color": "#52c41a"},
    "watchlist": {"min_score": 60, "label": "关注", "color": "#1890ff"},
    "pending": {"min_score": 0, "label": "待观察", "color": "#8c8c8c"},
}


def score_linear(value: float, max_score: float, full: float, zero: float) -> float:
    """线性插值评分。"""
    if full == zero:
        return max_score if value >= full else 0
    ratio = (value - zero) / (full - zero)
    return round(max(0, min(max_score, ratio * max_score)), 2)


def score_reverse_linear(value: float, max_score: float, full: float, zero: float) -> float:
    """反向线性评分（值越低得分越高）。"""
    if zero == full:
        return max_score if value <= full else 0
    ratio = (zero - value) / (zero - full)
    return round(max(0, min(max_score, ratio * max_score)), 2)


def score_log_step(value: float, max_score: float) -> float:
    """对数阶梯评分（营收规模专用，单位：万元）。"""
    if value >= 50000:      # ≥5亿
        return max_score
    elif value >= 10000:    # 1亿-5亿
        return round(max_score * 0.75, 2)
    elif value >= 3000:     # 3000万-1亿
        return round(max_score * 0.50, 2)
    elif value >= 500:      # 500万-3000万
        return round(max_score * 0.25, 2)
    else:
        return 0


def score_qualitative(level: str, max_score: float) -> float:
    """定性五档评分。

    Args:
        level: 优秀/良好/一般/较差/差
        max_score: 该指标满分
    """
    level_map = {
        "优秀": 1.0, "良好": 0.75, "一般": 0.50, "较差": 0.25, "差": 0.0,
    }
    ratio = level_map.get(level, 0.5)
    return round(max_score * ratio, 2)


def score_step(value: float, max_score: float) -> float:
    """分档赋分（直接传入分档后的得分值）。"""
    return round(max(0, min(max_score, value)), 2)


def score_switch(value: bool, max_score: float) -> float:
    """开关式评分。True=满分, False=0分。"""
    return max_score if value else 0


def calculate_module_score(dims_config: dict[str, Any], inputs: dict[str, Any]) -> dict[str, Any]:
    """计算单个模块（企业/技术/集团）的各维度得分。

    Args:
        dims_config: 维度配置定义
        inputs: 各指标的输入值
    Returns:
        {"total": float, "dimensions": [...]}
    """
    dimensions: list[dict] = []
    module_total = 0.0

    for dim_name, dim_cfg in dims_config.items():
        dim_score = 0.0
        indicator_details: list[dict] = []

        for ind_name, ind_cfg in dim_cfg["indicators"].items():
            raw_value = inputs.get(dim_name, {}).get(ind_name)
            method = ind_cfg["method"]
            max_s = ind_cfg["max"]

            if raw_value is None:
                score = 0.0
            elif method == "linear":
                score = score_linear(float(raw_value), max_s, ind_cfg["full"], ind_cfg["zero"])
            elif method == "reverse_linear":
                score = score_reverse_linear(float(raw_value), max_s, ind_cfg["full"], ind_cfg["zero"])
            elif method == "log_step":
                score = score_log_step(float(raw_value), max_s)
            elif method == "qualitative":
                score = score_qualitative(str(raw_value), max_s)
            elif method == "step":
                score = score_step(float(raw_value), max_s)
            elif method == "switch":
                score = score_switch(bool(raw_value), max_s)
            elif method == "reverse_step":
                # 反向分档: 满分减去输入值（输入越高扣分越多）
                score = round(max(0, min(max_s, max_s - float(raw_value))), 2)
            else:
                score = 0.0

            indicator_details.append({
                "name": ind_name,
                "raw_value": raw_value,
                "score": score,
                "max_score": max_s,
            })
            dim_score += score

        dim_score = round(min(dim_score, dim_cfg["max_score"]), 2)
        module_total += dim_score
        dimensions.append({
            "name": dim_name,
            "score": dim_score,
            "max_score": dim_cfg["max_score"],
            "indicators": indicator_details,
        })

    return {"total": round(module_total, 2), "dimensions": dimensions}


def evaluate_target(inputs: dict[str, Any], config: dict[str, Any] | None = None) -> dict[str, Any]:
    """对单个标的执行完整评分。

    Args:
        inputs: {
            "name": "企业名称",
            "enterprise": {维度名: {指标名: 值}},
            "tech": {维度名: {指标名: 值}},
            "group": {维度名: {指标名: 值}},
        }
        config: 可选模型配置覆盖
    """
    cfg = config or {}
    weights = cfg.get("weights", DEFAULT_MODULE_WEIGHTS)
    total_weight = sum(weights.values())

    # 计算各模块得分
    enterprise_result = calculate_module_score(
        cfg.get("enterprise_dims", DEFAULT_ENTERPRISE_DIMS),
        inputs.get("enterprise", {}),
    )
    tech_result = calculate_module_score(
        cfg.get("tech_dims", DEFAULT_TECH_DIMS),
        inputs.get("tech", {}),
    )
    group_result = calculate_module_score(
        cfg.get("group_dims", DEFAULT_GROUP_DIMS),
        inputs.get("group", {}),
    )

    # 归一化至100分
    raw_total = enterprise_result["total"] + tech_result["total"] + group_result["total"]
    normalized_total = round(raw_total / total_weight * 100, 1) if total_weight > 0 else 0

    # 分层判定
    thresholds = cfg.get("tier_thresholds", DEFAULT_TIER_THRESHOLDS)
    if normalized_total >= thresholds["recommended"]["min_score"]:
        tier = thresholds["recommended"]
    elif normalized_total >= thresholds["watchlist"]["min_score"]:
        tier = thresholds["watchlist"]
    else:
        tier = thresholds["pending"]

    return {
        "name": inputs.get("name", "未知标的"),
        "total_score": normalized_total,
        "tier": tier["label"],
        "tier_color": tier["color"],
        "modules": {
            "enterprise": {
                "score": enterprise_result["total"],
                "max": weights["企业评价"],
                "dimensions": enterprise_result["dimensions"],
            },
            "tech": {
                "score": tech_result["total"],
                "max": weights["技术评价"],
                "dimensions": tech_result["dimensions"],
            },
            "group": {
                "score": group_result["total"],
                "max": weights["集团合作"],
                "dimensions": group_result["dimensions"],
            },
        },
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(
            "用法: python scoring_engine.py <input.json> [config.json]\n"
            "输入 JSON 格式:\n"
            '  {"name": "企业A", "enterprise": {...}, "tech": {...}, "group": {...}}',
            file=sys.stderr,
        )
        sys.exit(1)

    with open(sys.argv[1], encoding="utf-8") as f:
        input_data = json.load(f)

    config_data = None
    if len(sys.argv) > 2:
        with open(sys.argv[2], encoding="utf-8") as f:
            config_data = json.load(f)

    result = evaluate_target(input_data, config_data)
    print(json.dumps(result, ensure_ascii=False, indent=2))
