"""BP 用户反馈收集与自主学习工具 — 记录反馈、统计分析、关键词更新、规则优化建议。

使用方式：
    # 记录提取字段修正反馈
    python bp_learner.py record-feedback --type extraction --file "XX公司BP.pdf" \
        --field "basic_info.company_name" --original "XX科技" --corrected "XX智能科技有限公司" \
        --reason "公司全称识别不完整" --log assets/feedback-log.json

    # 记录初筛结果调整反馈
    python bp_learner.py record-feedback --type screening --file "XX公司BP.pdf" \
        --field "screening_level" --original "C" --corrected "A" \
        --reason "该公司虽注册资本较低但技术壁垒显著" --log assets/feedback-log.json

    # 查看历史反馈统计
    python bp_learner.py stats --feedback assets/feedback-log.json

    # 基于反馈更新关键词库
    python bp_learner.py update-keywords --feedback assets/feedback-log.json --keywords-out updated_keywords.json

    # 基于历史初筛结果建议规则优化
    python bp_learner.py suggest-rules --feedback assets/feedback-log.json --output rule_suggestions.json
"""

from __future__ import annotations

import argparse
import sys
from collections import Counter
from typing import Any

from bp_utils import load_json, save_json, utc_now_iso


# ── 常量 ──────────────────────────────────────────────────────

FEEDBACK_TYPE_EXTRACTION = "extraction"  # 提取字段修正
FEEDBACK_TYPE_SCREENING = "screening"    # 初筛结果调整
FEEDBACK_TYPES: list[str] = [FEEDBACK_TYPE_EXTRACTION, FEEDBACK_TYPE_SCREENING]

# 用于分析初筛修正原因的关键维度词，覆盖投资决策常见维度
REASON_ANALYSIS_KEYWORDS: list[str] = [
    "行业", "团队", "技术", "融资", "规模", "专利", "壁垒", "风险",
]

SCREENING_LEVEL_ORDER: dict[str, int] = {"S": 5, "A": 4, "B": 3, "C": 2, "D": 1}


# ── 内部工具 ──────────────────────────────────────────────────

def _load_feedbacks_by_type(
    feedback_path: str,
    feedback_type: str,
) -> list[dict[str, Any]]:
    """从日志中加载并过滤指定类型的反馈记录。"""
    log_data = load_json(feedback_path)
    feedbacks: list[dict[str, Any]] = log_data.get("feedbacks", [])
    return [fb for fb in feedbacks if fb.get("type") == feedback_type]


# ── 反馈记录 ────────────────────────────────────────────────────

def record_feedback(
    log_path: str,
    feedback_type: str,
    bp_file: str,
    field: str,
    original_value: str,
    corrected_value: str,
    reason: str | None = None,
) -> dict[str, Any]:
    """记录一条用户反馈到日志文件。

    参数:
        log_path: 反馈日志文件路径
        feedback_type: 反馈类型（extraction=提取修正, screening=初筛调整）
        bp_file: 原始 BP 文件名
        field: 被修正的字段路径（如 basic_info.company_name）
        original_value: 原始值
        corrected_value: 修正后的值
        reason: 修正原因（可选）

    返回:
        新增的反馈记录
    """
    try:
        log_data = load_json(log_path)
    except Exception:
        log_data = {"version": "1.0", "feedbacks": []}

    feedbacks: list[dict[str, Any]] = log_data.get("feedbacks", [])

    entry: dict[str, Any] = {
        "id": len(feedbacks) + 1,
        "type": feedback_type,
        "bp_file": bp_file,
        "field": field,
        "original_value": original_value,
        "corrected_value": corrected_value,
        "reason": reason,
        "recorded_at": utc_now_iso(),
    }

    feedbacks.append(entry)
    log_data["feedbacks"] = feedbacks
    log_data["last_updated"] = utc_now_iso()

    save_json(log_path, log_data)
    print(f"已记录反馈 #{entry['id']}：{feedback_type} - {field}")
    return entry


# ── 反馈统计 ────────────────────────────────────────────────────

def generate_stats(feedback_path: str) -> dict[str, Any]:
    """统计反馈日志，输出各维度汇总。"""
    log_data = load_json(feedback_path)
    feedbacks: list[dict[str, Any]] = log_data.get("feedbacks", [])

    if not feedbacks:
        print("暂无反馈记录。")
        return {"total": 0}

    type_counter: Counter[str] = Counter()
    field_counter: Counter[str] = Counter()
    file_counter: Counter[str] = Counter()

    for fb in feedbacks:
        type_counter[fb.get("type", "unknown")] += 1
        field_counter[fb.get("field", "unknown")] += 1
        file_counter[fb.get("bp_file", "unknown")] += 1

    stats: dict[str, Any] = {
        "total": len(feedbacks),
        "by_type": {
            FEEDBACK_TYPE_EXTRACTION: type_counter.get(FEEDBACK_TYPE_EXTRACTION, 0),
            FEEDBACK_TYPE_SCREENING: type_counter.get(FEEDBACK_TYPE_SCREENING, 0),
        },
        "top_corrected_fields": field_counter.most_common(10),
        "top_files": file_counter.most_common(5),
        "generated_at": utc_now_iso(),
    }

    print(f"\n反馈统计（共 {stats['total']} 条）：")
    print(f"  提取修正：{stats['by_type'][FEEDBACK_TYPE_EXTRACTION]} 条")
    print(f"  初筛调整：{stats['by_type'][FEEDBACK_TYPE_SCREENING]} 条")
    print(f"\n高频修正字段 TOP 10：")
    for field, count in stats["top_corrected_fields"]:
        print(f"  {field}: {count} 次")

    return stats


# ── 关键词库更新建议 ──────────────────────────────────────────

def suggest_keyword_updates(feedback_path: str, output_path: str) -> dict[str, Any]:
    """基于提取修正反馈，建议关键词库更新。

    分析规则：
    - 同一字段被修正 >= 2 次 → 建议检查关键词库覆盖度
    - 提取结果为空但实际有值 → 建议补充该维度的关键词
    """
    extraction_fbs = _load_feedbacks_by_type(feedback_path, FEEDBACK_TYPE_EXTRACTION)

    if not extraction_fbs:
        print("暂无提取类反馈，无法生成关键词更新建议。")
        return {"suggestions": []}

    field_groups: dict[str, list[dict[str, Any]]] = {}
    for fb in extraction_fbs:
        field = fb.get("field", "unknown")
        field_groups.setdefault(field, []).append(fb)

    suggestions: list[dict[str, Any]] = []
    for field, fbs in field_groups.items():
        if len(fbs) >= 2:
            # 提取修正后的值中可能包含新关键词
            corrected_values = [fb.get("corrected_value", "") for fb in fbs]
            reasons = [fb.get("reason", "") for fb in fbs if fb.get("reason")]

            suggestions.append({
                "field": field,
                "correction_count": len(fbs),
                "sample_corrections": corrected_values[:5],
                "reasons": reasons[:3],
                "suggestion": f"字段 '{field}' 被修正 {len(fbs)} 次，建议检查关键词库是否覆盖相关表述",
            })

    result: dict[str, Any] = {
        "total_extraction_feedbacks": len(extraction_fbs),
        "fields_with_issues": len(suggestions),
        "suggestions": suggestions,
        "generated_at": utc_now_iso(),
    }

    save_json(output_path, result)
    print(f"\n关键词更新建议已保存: {output_path}")
    print(f"  分析提取反馈 {len(extraction_fbs)} 条，发现 {len(suggestions)} 个字段需关注")
    return result


# ── 规则优化建议 ──────────────────────────────────────────────

def suggest_rule_updates(feedback_path: str, output_path: str) -> dict[str, Any]:
    """基于初筛调整反馈，建议规则优化。

    分析规则：
    - 否决被改为通过/待定 → 否决规则可能过严，建议放宽
    - 通过被改为否决 → 准入规则可能过松，建议收紧
    - 待定被改为通过 → 可考虑新增准入规则自动通过
    - 同一规则被频繁调整 → 该规则需重新评估
    """
    screening_fbs = _load_feedbacks_by_type(feedback_path, FEEDBACK_TYPE_SCREENING)

    if not screening_fbs:
        print("暂无初筛调整反馈，无法生成规则优化建议。")
        return {"suggestions": []}

    suggestions: list[dict[str, Any]] = []

    upgrade_count = 0
    downgrade_count = 0

    for fb in screening_fbs:
        original = fb.get("original_value", "")
        corrected = fb.get("corrected_value", "")
        orig_rank = SCREENING_LEVEL_ORDER.get(original, 0)
        corr_rank = SCREENING_LEVEL_ORDER.get(corrected, 0)

        if corr_rank > orig_rank:
            upgrade_count += 1
        elif corr_rank < orig_rank:
            downgrade_count += 1

    if upgrade_count > downgrade_count:
        suggestions.append({
            "direction": "放宽",
            "detail": f"共 {upgrade_count} 次向上调整 vs {downgrade_count} 次向下调整",
            "suggestion": "当前规则整体偏严格，建议适当放宽准入条件或否决阈值",
        })
    elif downgrade_count > upgrade_count:
        suggestions.append({
            "direction": "收紧",
            "detail": f"共 {downgrade_count} 次向下调整 vs {upgrade_count} 次向上调整",
            "suggestion": "当前规则整体偏宽松，建议收紧准入条件或增加否决项",
        })

    reason_keywords: Counter[str] = Counter()
    for fb in screening_fbs:
        reason = fb.get("reason", "")
        if reason:
            for keyword in REASON_ANALYSIS_KEYWORDS:
                if keyword in reason:
                    reason_keywords[keyword] += 1

    if reason_keywords:
        top_reasons = reason_keywords.most_common(5)
        suggestions.append({
            "direction": "关注维度",
            "detail": f"修正原因中高频词：{', '.join(f'{k}({v}次)' for k, v in top_reasons)}",
            "suggestion": "建议在以上维度增加更细粒度的规则",
        })

    result: dict[str, Any] = {
        "total_screening_feedbacks": len(screening_fbs),
        "upgrade_count": upgrade_count,
        "downgrade_count": downgrade_count,
        "suggestions": suggestions,
        "generated_at": utc_now_iso(),
    }

    save_json(output_path, result)
    print(f"\n规则优化建议已保存: {output_path}")
    print(f"  分析初筛反馈 {len(screening_fbs)} 条，生成 {len(suggestions)} 条建议")
    return result


# ── CLI 入口 ────────────────────────────────────────────────────

def cmd_record_feedback(args: argparse.Namespace) -> None:
    """记录反馈。"""
    record_feedback(
        log_path=args.log,
        feedback_type=args.type,
        bp_file=args.file,
        field=args.field,
        original_value=args.original,
        corrected_value=args.corrected,
        reason=args.reason,
    )


def cmd_stats(args: argparse.Namespace) -> None:
    """查看反馈统计。"""
    stats = generate_stats(args.feedback)
    if args.output:
        save_json(args.output, stats)
        print(f"统计结果已保存: {args.output}")


def cmd_update_keywords(args: argparse.Namespace) -> None:
    """生成关键词更新建议。"""
    suggest_keyword_updates(args.feedback, args.keywords_out)


def cmd_suggest_rules(args: argparse.Namespace) -> None:
    """生成规则优化建议。"""
    suggest_rule_updates(args.feedback, args.output)


def main() -> None:
    """命令行入口。"""
    parser = argparse.ArgumentParser(description="BP 用户反馈收集与自主学习工具")
    subparsers = parser.add_subparsers(dest="command", help="功能命令")

    # record-feedback
    p_record = subparsers.add_parser("record-feedback", help="记录用户反馈")
    p_record.add_argument("--type", required=True, choices=FEEDBACK_TYPES, help="反馈类型")
    p_record.add_argument("--file", required=True, help="BP 文件名")
    p_record.add_argument("--field", required=True, help="被修正的字段路径")
    p_record.add_argument("--original", required=True, help="原始值")
    p_record.add_argument("--corrected", required=True, help="修正后的值")
    p_record.add_argument("--reason", default=None, help="修正原因")
    p_record.add_argument("--log", default="assets/feedback-log.json", help="反馈日志路径")
    p_record.set_defaults(func=cmd_record_feedback)

    # stats
    p_stats = subparsers.add_parser("stats", help="查看反馈统计")
    p_stats.add_argument("--feedback", required=True, help="反馈日志路径")
    p_stats.add_argument("--output", default=None, help="统计结果输出路径（可选）")
    p_stats.set_defaults(func=cmd_stats)

    # update-keywords
    p_kw = subparsers.add_parser("update-keywords", help="生成关键词更新建议")
    p_kw.add_argument("--feedback", required=True, help="反馈日志路径")
    p_kw.add_argument("--keywords-out", required=True, help="关键词建议输出路径")
    p_kw.set_defaults(func=cmd_update_keywords)

    # suggest-rules
    p_rules = subparsers.add_parser("suggest-rules", help="生成规则优化建议")
    p_rules.add_argument("--feedback", required=True, help="反馈日志路径")
    p_rules.add_argument("--output", required=True, help="建议输出路径")
    p_rules.set_defaults(func=cmd_suggest_rules)

    args = parser.parse_args()
    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(1)
    args.func(args)


if __name__ == "__main__":
    main()
