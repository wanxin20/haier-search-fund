#!/usr/bin/env python3
"""漏斗筛选脚本 — 执行初筛(硬性门槛)和复筛(量化排序)。"""

from __future__ import annotations

import copy
import sys
import json
from datetime import datetime, date
from typing import Any


# ── 默认初筛条件 ──────────────────────────────────────────────

DEFAULT_FILTER_CONDITIONS = {
    "F01": {
        "name": "企业存续状态",
        "enabled": True,
        "configurable": False,
        "check": "status_active",
    },
    "F02": {
        "name": "行业黑名单",
        "enabled": True,
        "configurable": False,
        "check": "industry_whitelist",
        "blacklist": [],
    },
    "F03": {
        "name": "成立年限",
        "enabled": True,
        "configurable": True,
        "check": "min_years",
        "threshold": 1,
    },
    "F04": {
        "name": "营收规模",
        "enabled": True,
        "configurable": True,
        "check": "min_revenue",
        "threshold": 500,
    },
    "F05": {
        "name": "重大法律风险",
        "enabled": True,
        "configurable": True,
        "check": "no_legal_risk",
    },
    "F06": {
        "name": "实控人风险",
        "enabled": True,
        "configurable": True,
        "check": "no_controller_risk",
    },
    "F07": {
        "name": "融资轮次",
        "enabled": False,
        "configurable": True,
        "check": "funding_round",
        "allowed_rounds": [],
    },
    "F08": {
        "name": "估值区间",
        "enabled": False,
        "configurable": True,
        "check": "valuation_range",
        "min_valuation": None,
        "max_valuation": None,
    },
    "F09": {
        "name": "地域限制",
        "enabled": False,
        "configurable": True,
        "check": "location_whitelist",
        "allowed_locations": [],
    },
    "F10": {
        "name": "净利润",
        "enabled": False,
        "configurable": True,
        "check": "min_profit",
        "threshold": None,
    },
}

# ── 分层阈值 ──────────────────────────────────────────────────

DEFAULT_TIER_CONFIG = {
    "recommended": {"min_score": 75, "label": "推荐", "action": "进入尽职调查"},
    "watchlist": {"min_score": 60, "label": "关注", "action": "持续跟踪，下期复评"},
    "pending": {"min_score": 0, "label": "待观察", "action": "定期复评，关注变化"},
}


def _check_condition(target: dict, condition: dict) -> tuple[bool, str]:
    """检查单个初筛条件。

    Returns:
        (passed, reason): 是否通过，未通过的原因描述
    """
    check_type = condition["check"]

    if check_type == "status_active":
        status = target.get("status", "").strip()
        bad_statuses = ["已注销", "吊销", "清算", "注销", "revoked", "cancelled"]
        if any(s in status for s in bad_statuses):
            return False, f"企业状态为'{status}'，不满足存续条件"
        return True, ""

    elif check_type == "industry_whitelist":
        industry = target.get("industry", "")
        blacklist = condition.get("blacklist", [])
        if blacklist and industry in blacklist:
            return False, f"所属行业'{industry}'在黑名单中"
        return True, ""

    elif check_type == "min_years":
        threshold = condition.get("threshold", 1)
        established = target.get("established_date") or target.get("established_years")
        if established is None:
            return True, ""  # 数据缺失不淘汰
        if isinstance(established, (int, float)):
            years = established
        else:
            try:
                est_date = datetime.strptime(str(established)[:10], "%Y-%m-%d").date()
                years = (date.today() - est_date).days / 365.25
            except (ValueError, TypeError):
                return True, ""
        if years < threshold:
            return False, f"成立仅{years:.1f}年，低于{threshold}年门槛"
        return True, ""

    elif check_type == "min_revenue":
        threshold = condition.get("threshold", 500)
        revenue = target.get("revenue")
        if revenue is None:
            return True, ""
        try:
            rev = float(revenue)
        except (ValueError, TypeError):
            return True, ""
        if rev < threshold:
            return False, f"营收{rev}万元，低于{threshold}万元门槛"
        return True, ""

    elif check_type == "no_legal_risk":
        has_risk = target.get("legal_risk", False)
        if has_risk:
            return False, "存在重大法律风险（诉讼/失信）"
        return True, ""

    elif check_type == "no_controller_risk":
        has_risk = target.get("controller_risk", False)
        if has_risk:
            return False, "实控人存在重大负面记录"
        return True, ""

    elif check_type == "funding_round":
        allowed = condition.get("allowed_rounds", [])
        if not allowed:
            return True, ""
        current_round = target.get("funding_round", "")
        if current_round and current_round not in allowed:
            return False, f"融资轮次'{current_round}'不在允许范围内"
        return True, ""

    elif check_type == "valuation_range":
        min_val = condition.get("min_valuation")
        max_val = condition.get("max_valuation")
        valuation = target.get("valuation")
        if valuation is None:
            return True, ""
        try:
            val = float(valuation)
        except (ValueError, TypeError):
            return True, ""
        if min_val is not None and val < min_val:
            return False, f"估值{val}亿低于下限{min_val}亿"
        if max_val is not None and val > max_val:
            return False, f"估值{val}亿高于上限{max_val}亿"
        return True, ""

    elif check_type == "location_whitelist":
        allowed = condition.get("allowed_locations", [])
        if not allowed:
            return True, ""
        location = target.get("location", "")
        if location and not any(loc in location for loc in allowed):
            return False, f"所在地'{location}'不在允许区域内"
        return True, ""

    elif check_type == "min_profit":
        threshold = condition.get("threshold")
        if threshold is None:
            return True, ""
        profit = target.get("net_profit")
        if profit is None:
            return True, ""
        try:
            p = float(profit)
        except (ValueError, TypeError):
            return True, ""
        if p < threshold:
            return False, f"净利润{p}万元，低于{threshold}万元门槛"
        return True, ""

    return True, ""


def initial_screening(
    targets: list[dict],
    conditions: dict | None = None,
) -> dict:
    """执行初筛。

    Args:
        targets: 标的列表
        conditions: 自定义筛选条件（覆盖默认条件）
    """
    conds = copy.deepcopy(DEFAULT_FILTER_CONDITIONS)
    if conditions:
        for k, v in conditions.items():
            if k in conds:
                conds[k].update(v)
            else:
                conds[k] = v

    passed: list[dict] = []
    eliminated: list[dict] = []
    condition_hit_count: dict[str, int] = {k: 0 for k in conds}

    for target in targets:
        reasons: list[dict] = []
        all_passed = True

        for cond_id, cond in conds.items():
            if not cond.get("enabled", True):
                continue
            ok, reason = _check_condition(target, cond)
            if not ok:
                all_passed = False
                reasons.append({
                    "condition": cond_id,
                    "label": cond["name"],
                    "detail": reason,
                })
                condition_hit_count[cond_id] += 1

        if all_passed:
            passed.append({"name": target.get("name", "未知"), "data": target})
        else:
            eliminated.append({
                "name": target.get("name", "未知"),
                "elimination_reasons": reasons,
            })

    total = len(targets)
    return {
        "total_count": total,
        "passed_count": len(passed),
        "eliminated_count": len(eliminated),
        "pass_rate": f"{len(passed) / total * 100:.1f}%" if total > 0 else "0%",
        "condition_hit_stats": {
            cond_id: {"label": conds[cond_id]["name"], "hit_count": count}
            for cond_id, count in condition_hit_count.items()
            if count > 0
        },
        "passed_targets": passed,
        "eliminated_targets": eliminated,
    }


def tier_classification(
    scored_targets: list[dict],
    tier_config: dict | None = None,
) -> dict:
    """对已评分标的进行分层分类。

    Args:
        scored_targets: [{"name": ..., "total_score": ..., ...}]
        tier_config: 自定义分层阈值
    """
    config = tier_config or DEFAULT_TIER_CONFIG
    sorted_items = sorted(scored_targets, key=lambda x: x.get("total_score", 0), reverse=True)

    recommended: list[dict[str, Any]] = []
    watchlist: list[dict[str, Any]] = []
    pending: list[dict[str, Any]] = []

    for i, original in enumerate(sorted_items):
        t = {**original, "rank": i + 1}
        score = t.get("total_score", 0)
        if score >= config["recommended"]["min_score"]:
            t["tier"] = config["recommended"]["label"]
            recommended.append(t)
        elif score >= config["watchlist"]["min_score"]:
            t["tier"] = config["watchlist"]["label"]
            watchlist.append(t)
        else:
            t["tier"] = config["pending"]["label"]
            pending.append(t)

    scores = sorted(t.get("total_score", 0) for t in sorted_items)
    n = len(scores)

    if n > 0:
        mid = n // 2
        median = (scores[mid] + scores[mid - 1]) / 2 if n % 2 == 0 else scores[mid]
    else:
        median = 0

    return {
        "input_count": n,
        "results": {
            "recommended": {"count": len(recommended), "targets": recommended},
            "watchlist": {"count": len(watchlist), "targets": watchlist},
            "pending": {"count": len(pending), "targets": pending},
        },
        "statistics": {
            "mean_score": round(sum(scores) / n, 1) if n > 0 else 0,
            "median_score": round(median, 1),
            "max_score": round(scores[-1], 1) if n > 0 else 0,
            "min_score": round(scores[0], 1) if n > 0 else 0,
        },
    }


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(
            "用法:\n"
            "  python funnel_filter.py screen <targets.json> [conditions.json]\n"
            "  python funnel_filter.py tier <scored_targets.json> [tier_config.json]",
            file=sys.stderr,
        )
        sys.exit(1)

    mode = sys.argv[1]
    with open(sys.argv[2], encoding="utf-8") as f:
        data = json.load(f)

    if mode == "screen":
        custom_conds = None
        if len(sys.argv) > 3:
            with open(sys.argv[3], encoding="utf-8") as f:
                custom_conds = json.load(f)
        result = initial_screening(data if isinstance(data, list) else data.get("targets", []), custom_conds)
    elif mode == "tier":
        custom_tier = None
        if len(sys.argv) > 3:
            with open(sys.argv[3], encoding="utf-8") as f:
                custom_tier = json.load(f)
        result = tier_classification(data if isinstance(data, list) else data.get("targets", []), custom_tier)
    else:
        print(f"未知模式: {mode}", file=sys.stderr)
        sys.exit(1)

    print(json.dumps(result, ensure_ascii=False, indent=2))
