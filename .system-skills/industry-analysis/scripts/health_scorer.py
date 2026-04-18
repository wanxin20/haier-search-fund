"""细分产业健康度量化评分工具 — 六维度打分、加权计算、四级分级。

ESG 为强制横切项，不计入六维权重，但触发一票否决（ESG 总分 < 30 → 降为不健康）。

使用方式：
    python health_scorer.py --data dimensions.json --output scorecard.json

输入 JSON 格式（dimensions.json）：
{
    "target": "植入式电极",
    "dimensions": {
        "policy":     {"support": 25, "regulation": 20, "execution": 20, "regional": 15},
        "capital":    {"deal_count": 25, "growth": 20, "investor": 20, "difficulty": 15},
        "market":     {"size_growth": 25, "demand": 20, "landscape": 20, "concentration": 15},
        "technology": {"breakthrough": 25, "patents": 20, "maturity": 20, "commercialization": 15},
        "enterprise": {"core_ops": 25, "count_quality": 20, "supply_chain": 20, "survival": 15},
        "financial":  {"revenue_growth": 33, "profit_level": 25, "roe": 20}
    },
    "esg": {"environment": 25, "social": 25, "governance": 25}
}
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any


# ── 六维度元数据（单一真实来源）───────────────────────────────
# 每个维度合并：权重 + 中文名 + 三档阈值。档位阈值对应维度得分（0-100）。

DIMENSIONS: dict[str, dict[str, Any]] = {
    "policy": {
        "name": "政策环境",
        "weight": 0.15,
        "tiers": [
            {"key": "high", "name": "政策大力支持", "min": 80},
            {"key": "mid",  "name": "政策中性",     "min": 40},
            {"key": "low",  "name": "政策限制",     "min": 0},
        ],
    },
    "capital": {
        "name": "资本表现",
        "weight": 0.20,
        "tiers": [
            {"key": "high", "name": "资本高度活跃", "min": 80},
            {"key": "mid",  "name": "资本中性",     "min": 50},
            {"key": "low",  "name": "资本冷淡",     "min": 0},
        ],
    },
    "market": {
        "name": "市场表现",
        "weight": 0.20,
        "tiers": [
            {"key": "high", "name": "市场高增长/格局合理", "min": 80},
            {"key": "mid",  "name": "市场平稳/竞争激烈",   "min": 50},
            {"key": "low",  "name": "市场萎缩/垄断严重",   "min": 0},
        ],
    },
    "technology": {
        "name": "技术发展",
        "weight": 0.20,
        "tiers": [
            {"key": "high", "name": "技术快速突破/高商业化", "min": 80},
            {"key": "mid",  "name": "技术平稳/低商业化",     "min": 50},
            {"key": "low",  "name": "技术停滞/无突破",       "min": 0},
        ],
    },
    "enterprise": {
        "name": "企业生态",
        "weight": 0.15,
        "tiers": [
            {"key": "high", "name": "企业经营良好/配套完善", "min": 80},
            {"key": "mid",  "name": "企业经营平稳/配套一般", "min": 40},
            {"key": "low",  "name": "企业经营恶化/配套缺失", "min": 0},
        ],
    },
    "financial": {
        "name": "盈利与财务效益",
        "weight": 0.10,
        "tiers": [
            {"key": "high", "name": "盈利状况优良", "min": 70},
            {"key": "mid",  "name": "盈利状况一般", "min": 40},
            {"key": "low",  "name": "盈利状况较差", "min": 0},
        ],
    },
}

# ── 预警阈值 ──────────────────────────────────────────────────

HIGH_RISK_THRESHOLD = 50
CONCERN_THRESHOLD = 70
DUAL_LOW_THRESHOLD = 50
ESG_VETO_THRESHOLD = 30


# ── 四级分级（颜色从 graph-config.json 加载，单一真实来源）──

_CONFIG_PATH = Path(__file__).resolve().parent.parent / "assets" / "graph-config.json"


def _load_health_colors() -> dict[int, str]:
    """从 graph-config.json 读取健康四级颜色映射。失败时回退到内置默认。"""
    fallback = {1: "#22c55e", 2: "#84cc16", 3: "#f59e0b", 4: "#dc2626"}
    if not _CONFIG_PATH.exists():
        return fallback
    try:
        cfg = json.loads(_CONFIG_PATH.read_text(encoding="utf-8"))
        colors = cfg.get("health_colors", {})
        return {
            1: colors.get("level_1_excellent", fallback[1]),
            2: colors.get("level_2_good", fallback[2]),
            3: colors.get("level_3_subhealthy", fallback[3]),
            4: colors.get("level_4_unhealthy", fallback[4]),
        }
    except (OSError, json.JSONDecodeError):
        return fallback


HEALTH_COLORS = _load_health_colors()

HEALTH_LEVELS: list[dict[str, Any]] = [
    {"level": 1, "name": "优质健康", "min_score": 90,
     "description": "各维度表现优异，无明显风险，投资价值高",
     "action": "重点关注，积极布局"},
    {"level": 2, "name": "良好健康", "min_score": 70,
     "description": "核心维度表现良好，少量维度存在小幅短板，风险较低",
     "action": "选择性布局，关注弱项改善"},
    {"level": 3, "name": "亚健康", "min_score": 50,
     "description": "多个维度表现不佳，存在明显短板，风险较高",
     "action": "深入调研后决策，需风险对冲"},
    {"level": 4, "name": "不健康", "min_score": 0,
     "description": "核心维度表现恶化，存在重大风险，投资需谨慎",
     "action": "规避或退出，已有持仓制定退出计划"},
]


# ── 评分计算 ──────────────────────────────────────────────────

def calculate_dimension_score(sub_scores: dict[str, int | float]) -> float:
    """子项求和，上限 100。"""
    return min(sum(sub_scores.values()), 100.0)


def calculate_total_score(dimension_scores: dict[str, float]) -> float:
    """按权重计算加权总分（仅六维，不含 ESG）。未定义维度 key 会 KeyError 暴露 bug。"""
    return round(
        sum(score * DIMENSIONS[dim]["weight"] for dim, score in dimension_scores.items()),
        1,
    )


def determine_health_level(total_score: float) -> dict[str, Any]:
    """按总分匹配第一个 `score >= min_score` 的等级。"""
    return next(lv for lv in HEALTH_LEVELS if total_score >= lv["min_score"])


def determine_dimension_tier(dim_key: str, score: float) -> dict[str, Any]:
    """按维度得分匹配档位。档位按 min 降序排列，首个满足条件者返回。"""
    tiers = DIMENSIONS[dim_key]["tiers"]
    weight = DIMENSIONS[dim_key]["weight"]
    tier = next(t for t in tiers if score >= t["min"])
    # 加权区间由权重与档位阈值派生计算，避免硬编码漂移
    # 上界用 floor：例如 79*0.15=11.85 → 11（对齐档位分级档"6-11 分"而非 "6-12"）
    idx = tiers.index(tier)
    upper = 100 if idx == 0 else tiers[idx - 1]["min"] - 1
    lower = tier["min"]
    stars = {"high": "⭐⭐⭐", "mid": "⭐⭐", "low": "⭐"}[tier["key"]]
    return {
        **tier,
        "stars": stars,
        "weighted_range": f"{math.floor(lower * weight)}–{math.floor(upper * weight)} 分",
    }


# ── 预警与等级调整 ───────────────────────────────────────────

def generate_warnings(
    dimension_scores: dict[str, float],
    esg_total: float | None,
    low_dims: list[str],
) -> list[dict[str, Any]]:
    """生成单维度预警 + 双低预警 + ESG 预警（含缺失/否决两种）。"""
    warnings: list[dict[str, Any]] = []

    for dim, score in dimension_scores.items():
        name = DIMENSIONS[dim]["name"]
        if score < HIGH_RISK_THRESHOLD:
            warnings.append({"type": "high_risk", "alert_level": "🔴",
                             "dimension": name, "score": score,
                             "message": f"{name} 得分 {score}，存在高风险"})
        elif score < CONCERN_THRESHOLD:
            warnings.append({"type": "concern", "alert_level": "🟡",
                             "dimension": name, "score": score,
                             "message": f"{name} 得分 {score}，需关注"})

    if len(low_dims) >= 2:
        names = "、".join(DIMENSIONS[d]["name"] for d in low_dims)
        warnings.append({"type": "combined_low", "alert_level": "🔴",
                         "dimension": "组合", "score": None,
                         "message": f"双低预警：{names} 同时低于 {DUAL_LOW_THRESHOLD} 分，整体等级下调一级"})

    if esg_total is None:
        warnings.append({"type": "esg_missing", "alert_level": "🟡",
                         "dimension": "ESG 专项（横切）", "score": None,
                         "message": "ESG 数据缺失，未进行 ESG 专项评估（不触发否决，但报告须标注）"})
    elif esg_total < ESG_VETO_THRESHOLD:
        warnings.append({"type": "esg_veto", "alert_level": "🔴",
                         "dimension": "ESG 专项（横切）", "score": esg_total,
                         "message": f"ESG 一票否决：ESG 总分 {esg_total}（< {ESG_VETO_THRESHOLD}），整体等级降为「不健康」"})

    return warnings


def adjust_level(
    base: dict[str, Any],
    esg_total: float | None,
    low_count: int,
) -> dict[str, Any]:
    """应用 ESG 一票否决 + 双低降级。返回调整后的等级。"""
    level = base
    # ESG 缺失不触发否决（仅预警）；有数据且 < 阈值才否决
    if esg_total is not None and esg_total < ESG_VETO_THRESHOLD and level["level"] < 4:
        level = HEALTH_LEVELS[3]
    if low_count >= 2 and level["level"] < 4:
        level = HEALTH_LEVELS[min(level["level"], 3)]
    return level


# ── 评分卡生成 ────────────────────────────────────────────────

def generate_scorecard(data: dict[str, Any]) -> dict[str, Any]:
    """生成完整的健康度评分卡。"""
    target = data.get("target", "未知")
    dimensions = data.get("dimensions", {})
    esg_sub = data.get("esg")

    dimension_scores: dict[str, float] = {}
    dimension_details: list[dict[str, Any]] = []

    for dim_key, sub_scores in dimensions.items():
        score = calculate_dimension_score(sub_scores)
        dimension_scores[dim_key] = score
        tier = determine_dimension_tier(dim_key, score)
        meta = DIMENSIONS[dim_key]
        dimension_details.append({
            "dimension": meta["name"],
            "weight": f"{meta['weight'] * 100:.0f}%",
            "score": score,
            "weighted_score": round(score * meta["weight"], 2),
            "tier": tier["name"],
            "tier_stars": tier["stars"],
            "tier_weighted_range": tier["weighted_range"],
            "sub_scores": sub_scores,
        })

    esg_total: float | None = calculate_dimension_score(esg_sub) if esg_sub else None
    low_dims = [d for d, s in dimension_scores.items() if s < DUAL_LOW_THRESHOLD]

    total_score = calculate_total_score(dimension_scores)
    base_level = determine_health_level(total_score)
    final_level = adjust_level(base_level, esg_total, len(low_dims))

    warnings = generate_warnings(dimension_scores, esg_total, low_dims)

    return {
        "target": target,
        "total_score": total_score,
        "health_level": final_level["level"],
        "health_name": final_level["name"],
        "graph_color": HEALTH_COLORS[final_level["level"]],
        "level_description": final_level["description"],
        "action_suggestion": final_level["action"],
        "dimension_details": dimension_details,
        "esg_appendix": {
            "total": esg_total,
            "sub_scores": esg_sub or {},
            "veto_triggered": esg_total is not None and esg_total < ESG_VETO_THRESHOLD,
            "data_missing": esg_total is None,
        },
        "warnings": warnings,
        "original_level": base_level["level"],
        "adjusted": final_level["level"] != base_level["level"],
    }


# ── CLI 入口 ──────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(description="细分产业健康度量化评分工具")
    parser.add_argument("--data", required=True, help="维度数据 JSON 文件路径")
    parser.add_argument("--output", required=True, help="评分卡输出 JSON 文件路径")
    args = parser.parse_args()

    data_path = Path(args.data)
    if not data_path.exists():
        print(f"文件不存在: {args.data}")
        sys.exit(1)

    data = json.loads(data_path.read_text(encoding="utf-8"))
    scorecard = generate_scorecard(data)
    Path(args.output).write_text(
        json.dumps(scorecard, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"✅ 评分卡已生成: {args.output}")
    print(f"   评估对象: {scorecard['target']}")
    print(f"   加权总分: {scorecard['total_score']}")
    print(f"   健康等级: {scorecard['health_name']}（{scorecard['health_level']}级）")
    print(f"   图谱标注色: {scorecard['graph_color']}")
    esg = scorecard["esg_appendix"]
    if esg["data_missing"]:
        print("   ESG 专项: 数据缺失（未评估）")
    else:
        print(f"   ESG 专项总分: {esg['total']}")

    if scorecard["adjusted"]:
        print(f"   ⚠️ 等级已从 {scorecard['original_level']} 级调整为 {scorecard['health_level']} 级")

    for w in scorecard["warnings"]:
        print(f"   {w['alert_level']} {w['message']}")


if __name__ == "__main__":
    main()
