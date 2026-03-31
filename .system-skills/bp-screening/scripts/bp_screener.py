"""BP 智能初筛工具 — 可预设自定义规则完成自动 BP 初筛。

使用方式：
    # 使用默认规则初筛
    python bp_screener.py screen --extracted extracted.json --output screening_result.json

    # 使用自定义规则组初筛
    python bp_screener.py screen --extracted extracted.json --rules custom_rules.json --output screening_result.json

    # 批量初筛
    python bp_screener.py screen-batch --dir extracted_batch/ --rules rules.json --output batch_result.json

输入：bp_extractor.py 的提取结果 JSON + 规则配置 JSON
输出：初筛结果 JSON（通过/否决/待定 + 命中规则明细）
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

from bp_utils import load_json, nested_get, save_json, utc_now_iso


# ── 默认规则组 ────────────────────────────────────────────────

DEFAULT_RULES: dict[str, Any] = {
    "rule_group_name": "通用默认规则组",
    "rule_group_id": "default",
    "version": "1.0",
    "rules": {
        "veto": [
            {
                "rule_id": "V001",
                "field": "business_info.industry",
                "operator": "not_in",
                "value": [
                    "智能家居", "生物医药", "机器人", "新能源", "人工智能",
                    "新材料", "大健康", "具身智能", "脑机接口", "低空经济",
                    "氢能", "核聚变能", "半导体", "工业软件",
                ],
                "label": "行业不在集团主业投资方向内",
                "severity": "critical",
            },
            {
                "rule_id": "V002",
                "field": "basic_info.company_name",
                "operator": "is_null",
                "value": None,
                "label": "公司名称缺失，无法识别项目主体",
                "severity": "critical",
            },
            {
                "rule_id": "V003",
                "field": "funding_info.current_funding_amount",
                "operator": "is_null",
                "value": None,
                "label": "融资信息完全缺失，无法评估融资需求",
                "severity": "critical",
            },
        ],
        "admission": [
            {
                "rule_id": "A001",
                "field": "basic_info.registered_capital.value",
                "operator": ">=",
                "value": 100,
                "label": "注册资本≥100万元",
            },
            {
                "rule_id": "A002",
                "field": "completeness.total_score",
                "operator": ">=",
                "value": 40,
                "label": "信息完整度≥40分",
            },
        ],
        "pending": [
            {
                "rule_id": "P001",
                "field": "funding_info.current_funding_amount_fuzzy",
                "operator": "==",
                "value": True,
                "label": "融资金额为模糊表述，需确认具体金额",
            },
            {
                "rule_id": "P002",
                "field": "completeness.total_score",
                "operator": "between",
                "value": [40, 60],
                "label": "信息完整度40-60分，信息不足需补充",
            },
        ],
    },
}


# ── 规则引擎 ────────────────────────────────────────────────────

# 使用 bp_utils.nested_get 替代原 get_nested_value
get_nested_value = nested_get  # 保持内部兼容


def evaluate_rule(data: dict[str, Any], rule: dict[str, Any]) -> dict[str, Any]:
    """评估单条规则，返回评估结果。"""
    field_path = rule.get("field", "")
    operator = rule.get("operator", "")
    expected = rule.get("value")
    rule_id = rule.get("rule_id", "")
    label = rule.get("label", "")

    # 逻辑组合规则
    if "logic" in rule:
        return _evaluate_logic_rule(data, rule)

    actual = get_nested_value(data, field_path)

    triggered = False
    detail = ""

    if operator == "is_null":
        triggered = actual is None or actual == "" or actual == []
        detail = f"字段 {field_path} 值为空" if triggered else f"字段 {field_path} = {actual}"

    elif operator == "is_not_null":
        triggered = actual is not None and actual != "" and actual != []
        detail = f"字段 {field_path} = {actual}" if triggered else f"字段 {field_path} 值为空"

    elif operator == "==":
        triggered = actual == expected
        detail = f"{field_path} = {actual}（期望 {expected}）"

    elif operator == "!=":
        triggered = actual != expected
        detail = f"{field_path} = {actual}（不等于 {expected}）"

    elif operator == ">=":
        if actual is None:
            triggered = False
            detail = f"{field_path} 值为空，无法比较"
        else:
            triggered = float(actual) >= float(expected)
            detail = f"{field_path} = {actual}（阈值 ≥{expected}）"

    elif operator == "<=":
        if actual is None:
            triggered = False
            detail = f"{field_path} 值为空，无法比较"
        else:
            triggered = float(actual) <= float(expected)
            detail = f"{field_path} = {actual}（阈值 ≤{expected}）"

    elif operator == ">":
        if actual is None:
            triggered = False
            detail = f"{field_path} 值为空，无法比较"
        else:
            triggered = float(actual) > float(expected)
            detail = f"{field_path} = {actual}（阈值 >{expected}）"

    elif operator == "<":
        if actual is None:
            triggered = False
            detail = f"{field_path} 值为空，无法比较"
        else:
            triggered = float(actual) < float(expected)
            detail = f"{field_path} = {actual}（阈值 <{expected}）"

    elif operator == "in":
        if actual is None:
            triggered = False
            detail = f"{field_path} 值为空"
        elif isinstance(expected, list):
            # 支持模糊匹配：actual 包含任一 expected 项
            triggered = any(str(e) in str(actual) for e in expected) if actual else False
            detail = f"{field_path} = {actual}（白名单: {expected}）"
        else:
            triggered = str(expected) in str(actual)
            detail = f"{field_path} = {actual}"

    elif operator == "not_in":
        if actual is None:
            triggered = True  # 空值视为不在白名单内
            detail = f"{field_path} 值为空，不在白名单内"
        elif isinstance(expected, list):
            triggered = not any(str(e) in str(actual) for e in expected)
            detail = f"{field_path} = {actual}（白名单: {expected}）"
        else:
            triggered = str(expected) not in str(actual)
            detail = f"{field_path} = {actual}"

    elif operator == "contains":
        if actual is None:
            triggered = False
            detail = f"{field_path} 值为空"
        else:
            actual_str = str(actual) if not isinstance(actual, list) else " ".join(str(i) for i in actual)
            triggered = str(expected) in actual_str
            detail = f"{field_path} 包含 '{expected}'"

    elif operator == "not_contains":
        if actual is None:
            triggered = True
            detail = f"{field_path} 值为空"
        else:
            actual_str = str(actual) if not isinstance(actual, list) else " ".join(str(i) for i in actual)
            triggered = str(expected) not in actual_str
            detail = f"{field_path} 不包含 '{expected}'"

    elif operator == "between":
        if actual is None:
            triggered = False
            detail = f"{field_path} 值为空"
        elif isinstance(expected, list) and len(expected) == 2:
            triggered = float(expected[0]) <= float(actual) <= float(expected[1])
            detail = f"{field_path} = {actual}（区间 [{expected[0]}, {expected[1]}]）"

    return {
        "rule_id": rule_id,
        "label": label,
        "triggered": triggered,
        "detail": detail,
        "field": field_path,
        "actual_value": actual,
        "expected_value": expected,
    }


def _evaluate_logic_rule(data: dict[str, Any], rule: dict[str, Any]) -> dict[str, Any]:
    """评估逻辑组合规则。"""
    logic = rule.get("logic", "AND")
    conditions = rule.get("conditions", [])
    rule_id = rule.get("rule_id", "")
    label = rule.get("label", "")

    sub_results = []
    for condition in conditions:
        sub_rule = {
            "rule_id": f"{rule_id}_sub",
            "label": "",
            **condition,
        }
        result = evaluate_rule(data, sub_rule)
        sub_results.append(result)

    if logic == "AND":
        triggered = all(r["triggered"] for r in sub_results)
    elif logic == "OR":
        triggered = any(r["triggered"] for r in sub_results)
    elif logic == "NOT":
        triggered = not all(r["triggered"] for r in sub_results)
    else:
        triggered = False

    return {
        "rule_id": rule_id,
        "label": label,
        "triggered": triggered,
        "detail": f"逻辑组合({logic}): {sum(1 for r in sub_results if r['triggered'])}/{len(sub_results)} 条件满足",
        "sub_results": sub_results,
    }


# ── 初筛执行 ────────────────────────────────────────────────────

def screen_bp(extracted: dict[str, Any], rules: dict[str, Any] | None = None) -> dict[str, Any]:
    """对单个 BP 提取结果执行初筛。"""
    if rules is None:
        rules = DEFAULT_RULES

    rule_config = rules.get("rules", {})
    veto_rules = rule_config.get("veto", [])
    admission_rules = rule_config.get("admission", [])
    pending_rules = rule_config.get("pending", [])

    # 1. 评估否决项
    veto_results = [evaluate_rule(extracted, r) for r in veto_rules]
    veto_triggered = [r for r in veto_results if r["triggered"]]

    # 否决时跳过后续评估
    admission_passed: list[dict[str, Any]] = []
    admission_failed: list[dict[str, Any]] = []
    pending_triggered: list[dict[str, Any]] = []

    if not veto_triggered:
        # 2. 评估准入规则
        admission_results = [evaluate_rule(extracted, r) for r in admission_rules]
        admission_passed = [r for r in admission_results if r["triggered"]]
        admission_failed = [r for r in admission_results if not r["triggered"]]

        # 3. 评估待定规则
        pending_results = [evaluate_rule(extracted, r) for r in pending_rules]
        pending_triggered = [r for r in pending_results if r["triggered"]]

    # 4. 判定结果
    if veto_triggered:
        screening_result = "veto"
    elif admission_failed:
        screening_result = "fail"
    elif pending_triggered:
        screening_result = "pending"
    else:
        screening_result = "pass"

    # 5. 计算等级
    completeness_score = extracted.get("completeness", {}).get("total_score", 0)
    screening_level = _calculate_level(screening_result, completeness_score)

    return {
        "bp_file": extracted.get("file_name", ""),
        "company_name": get_nested_value(extracted, "basic_info.company_name"),
        "industry": get_nested_value(extracted, "business_info.industry"),
        "screening_result": screening_result,
        "screening_level": screening_level,
        "completeness_score": completeness_score,
        "veto_rules_triggered": [
            {"rule_id": r["rule_id"], "label": r["label"], "detail": r["detail"]}
            for r in veto_triggered
        ],
        "admission_rules_passed": [
            {"rule_id": r["rule_id"], "label": r["label"], "detail": r["detail"]}
            for r in admission_passed
        ],
        "admission_rules_failed": [
            {"rule_id": r["rule_id"], "label": r["label"], "detail": r["detail"]}
            for r in admission_failed
        ],
        "pending_rules_triggered": [
            {"rule_id": r["rule_id"], "label": r["label"], "detail": r["detail"]}
            for r in pending_triggered
        ],
        "rule_group_used": rules.get("rule_group_id", "default"),
        "screened_at": utc_now_iso(),
        "reviewer": None,
        "review_notes": None,
    }


def _calculate_level(result: str, completeness: float) -> str:
    """计算初筛等级。"""
    if result == "veto":
        return "D"
    if result == "fail":
        return "C"
    if result == "pending":
        return "B"
    # pass
    if completeness >= 80:
        return "S"
    elif completeness >= 60:
        return "A"
    else:
        return "B"


# ── CLI 入口 ────────────────────────────────────────────────────

def cmd_screen(args: argparse.Namespace) -> None:
    """单个 BP 初筛。"""
    extracted = load_json(args.extracted)
    rules = load_json(args.rules) if args.rules else None
    result = screen_bp(extracted, rules)
    save_json(args.output, result)

    level_labels = {"S": "优质项目", "A": "良好项目", "B": "待定项目", "C": "暂不符合", "D": "否决项目"}
    print(f"✅ 初筛完成: {result['bp_file']}")
    print(f"   结果: {result['screening_result']}（{result['screening_level']}级 — {level_labels.get(result['screening_level'], '')}）")
    if result["veto_rules_triggered"]:
        print(f"   否决项: {', '.join(r['label'] for r in result['veto_rules_triggered'])}")
    if result["pending_rules_triggered"]:
        print(f"   待定项: {', '.join(r['label'] for r in result['pending_rules_triggered'])}")


def cmd_screen_batch(args: argparse.Namespace) -> None:
    """批量 BP 初筛。"""
    batch_dir = Path(args.dir)
    if not batch_dir.exists():
        print(f"目录不存在: {args.dir}")
        sys.exit(1)

    rules = load_json(args.rules) if args.rules else None
    json_files = list(batch_dir.glob("*.json"))

    if not json_files:
        print(f"⚠️ 目录 {args.dir} 下未找到 JSON 文件")
        sys.exit(1)

    results = []
    level_counts: dict[str, int] = {"S": 0, "A": 0, "B": 0, "C": 0, "D": 0}

    for file_path in json_files:
        try:
            extracted = load_json(str(file_path))
            result = screen_bp(extracted, rules)
            results.append(result)
            level_counts[result["screening_level"]] = level_counts.get(result["screening_level"], 0) + 1
        except Exception as e:
            print(f"❌ 初筛失败: {file_path.name} — {e}")

    result_counts: dict[str, int] = {"pass": 0, "veto": 0, "pending": 0, "fail": 0}
    for r in results:
        result_counts[r["screening_result"]] = result_counts.get(r["screening_result"], 0) + 1

    output = {
        "batch_size": len(results),
        "level_distribution": level_counts,
        "pass_count": result_counts["pass"],
        "veto_count": result_counts["veto"],
        "pending_count": result_counts["pending"],
        "fail_count": result_counts["fail"],
        "screened_at": utc_now_iso(),
        "rule_group_used": rules.get("rule_group_id", "default") if rules else "default",
        "results": results,
    }
    save_json(args.output, output)

    print(f"✅ 批量初筛完成: {len(results)} 份 BP")
    print(f"   通过: {output['pass_count']} | 否决: {output['veto_count']} | 待定: {output['pending_count']} | 未达标: {output['fail_count']}")
    print(f"   等级分布: S={level_counts['S']} A={level_counts['A']} B={level_counts['B']} C={level_counts['C']} D={level_counts['D']}")


def main() -> None:
    """命令行入口。"""
    parser = argparse.ArgumentParser(description="BP 智能初筛工具")
    subparsers = parser.add_subparsers(dest="command", help="初筛命令")

    # screen
    p_screen = subparsers.add_parser("screen", help="单个 BP 初筛")
    p_screen.add_argument("--extracted", required=True, help="提取结果 JSON 文件")
    p_screen.add_argument("--rules", default=None, help="自定义规则组 JSON")
    p_screen.add_argument("--output", required=True, help="输出 JSON 路径")
    p_screen.set_defaults(func=cmd_screen)

    # screen-batch
    p_batch = subparsers.add_parser("screen-batch", help="批量 BP 初筛")
    p_batch.add_argument("--dir", required=True, help="提取结果 JSON 目录")
    p_batch.add_argument("--rules", default=None, help="自定义规则组 JSON")
    p_batch.add_argument("--output", required=True, help="输出 JSON 路径")
    p_batch.set_defaults(func=cmd_screen_batch)

    args = parser.parse_args()
    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(1)
    args.func(args)


if __name__ == "__main__":
    main()
