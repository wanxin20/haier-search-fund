"""
履约跟踪工具 — 时间节点提取、日程联动、履约台账管理。

支持命令：
  extract-dates     — 从条款数据中提取时间节点
  generate-schedule — 生成日程联动配置
  track             — 建立履约跟踪台账
  report            — 生成履约跟踪报告

依赖：pandas, jinja2
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
from datetime import datetime, timedelta
from typing import Any
from uuid import uuid4

logger = logging.getLogger(__name__)


# ── 常量 ──────────────────────────────────────────────────────

# 节点状态
NODE_STATUS_PENDING = "PENDING"
NODE_STATUS_UPCOMING = "UPCOMING"
NODE_STATUS_DUE = "DUE"
NODE_STATUS_OVERDUE = "OVERDUE"
NODE_STATUS_COMPLETED = "COMPLETED"
NODE_STATUS_CANCELLED = "CANCELLED"

# 提醒级别映射
REMINDER_PRESETS: dict[str, dict[str, Any]] = {
    "critical": {
        "label": "关键节点",
        "days_before": [30, 7, 3, 1, 0],
    },
    "important": {
        "label": "重要节点",
        "days_before": [7, 3, 1, 0],
    },
    "regular": {
        "label": "常规节点",
        "days_before": [3, 1, 0],
    },
    "periodic": {
        "label": "周期性节点",
        "days_before": [3, 0],
    },
}

# 节点类型 → 提醒级别映射
NODE_TYPE_PRESET: dict[str, str] = {
    "投资款支付": "critical",
    "对赌考核": "critical",
    "回购期限": "critical",
    "股权变更": "important",
    "信息披露": "regular",
    "协议生效/终止": "important",
    "担保到期": "important",
}

# 逾期预警级别
OVERDUE_LEVELS: list[dict[str, Any]] = [
    {"days": 1, "color": "orange", "escalate": False, "label": "轻度逾期"},
    {"days": 7, "color": "red", "escalate": True, "label": "中度逾期"},
    {"days": 30, "color": "red", "escalate": True, "label": "严重逾期"},
]

# 预警处理状态
ALERT_STATUSES = ["已处理", "待跟踪", "无需处理"]

# 条款类型 → 节点类型映射
_CLAUSE_TO_NODE_TYPE: dict[str, str] = {
    "投资款相关": "投资款支付",
    "对赌条款": "对赌考核",
    "回购条款": "回购期限",
    "股权相关": "股权变更",
    "知情权条款": "信息披露",
    "协议生效/终止条款": "协议生效/终止",
    "反担保条款": "担保到期",
}

# 上下文关键词 → 节点类型（与 clause_extractor 保持一致）
_NODE_TYPE_KEYWORDS: dict[str, list[str]] = {
    "投资款支付": ["支付", "出资", "汇入", "转账"],
    "对赌考核": ["对赌", "业绩", "考核", "承诺"],
    "回购期限": ["回购", "赎回"],
    "股权变更": ["工商", "登记", "解锁", "锁定"],
    "信息披露": ["报表", "报告", "披露", "审计"],
}

# ── 预编译正则 ────────────────────────────────────────────────

_RE_DATE_CN = re.compile(r"(\d{4})年(\d{1,2})月(\d{1,2})日")
_RE_DATE_DASH = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})")
_RE_DATE_SLASH = re.compile(r"(\d{4})/(\d{1,2})/(\d{1,2})")
_ABS_DATE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (_RE_DATE_CN, "{0}-{1:02d}-{2:02d}"),
    (_RE_DATE_DASH, "{0}-{1:02d}-{2:02d}"),
    (_RE_DATE_SLASH, "{0}-{1:02d}-{2:02d}"),
]

_RE_REL_WORKDAYS = re.compile(r"(\d+)\s*个工作日(?:内|以内)")
_RE_REL_DAYS = re.compile(r"(\d+)\s*(?:个自然日|日|天)(?:内|以内)")
_RE_REL_MONTHS = re.compile(r"(\d+)\s*个月(?:内|以内)")
_RE_REL_YEARS = re.compile(r"(\d+)\s*年(?:内|以内)")
_REL_DATE_PATTERNS: list[tuple[re.Pattern[str], float]] = [
    (_RE_REL_WORKDAYS, 1.4),   # 工作日 × 1.4 ≈ 自然日
    (_RE_REL_DAYS, 1.0),
    (_RE_REL_MONTHS, 30.0),
    (_RE_REL_YEARS, 365.0),
]

_NODE_CONTEXT_MAX = 200


# ── 时间节点提取 ──────────────────────────────────────────────

def extract_dates(clauses_data: dict[str, Any]) -> list[dict[str, Any]]:
    """
    从条款数据中提取所有时间节点。

    扫描条款原文中的日期信息，结合条款类型推断节点用途，
    生成标准化的时间节点列表。
    """
    nodes: list[dict[str, Any]] = []
    clauses = clauses_data.get("clauses", [])

    for clause in clauses:
        clause_type = clause.get("type", "")
        original_text = clause.get("original_text", "")
        section_ref = clause.get("section_ref", "")

        abs_dates = _extract_absolute_dates(original_text)
        for date_text, parsed_date in abs_dates:
            node = _build_date_node(
                date_text=date_text,
                parsed_date=parsed_date,
                clause_type=clause_type,
                clause_id=clause.get("clause_id", ""),
                section_ref=section_ref,
                context=original_text,
            )
            nodes.append(node)

        rel_dates = _extract_relative_dates(original_text)
        for date_text, days in rel_dates:
            node = _build_date_node(
                date_text=date_text,
                parsed_date=None,
                clause_type=clause_type,
                clause_id=clause.get("clause_id", ""),
                section_ref=section_ref,
                context=original_text,
                relative_days=days,
            )
            nodes.append(node)

    existing_nodes = clauses_data.get("time_nodes", [])
    seen_dates = {n["date_text"] for n in nodes}
    for existing in existing_nodes:
        if existing.get("date_text") not in seen_dates:
            nodes.append(existing)
            seen_dates.add(existing["date_text"])

    logger.info("提取时间节点: %d 个", len(nodes))
    return nodes


def _extract_absolute_dates(text: str) -> list[tuple[str, str | None]]:
    """提取绝对日期。"""
    results: list[tuple[str, str | None]] = []
    for pattern, fmt in _ABS_DATE_PATTERNS:
        for match in pattern.finditer(text):
            year, month, day = int(match.group(1)), int(match.group(2)), int(match.group(3))
            try:
                parsed = fmt.format(year, month, day)
                # 验证日期合法性
                datetime.strptime(parsed, "%Y-%m-%d")
                results.append((match.group(0), parsed))
            except ValueError:
                results.append((match.group(0), None))
    return results


def _extract_relative_dates(text: str) -> list[tuple[str, int]]:
    """提取相对日期（X天/工作日/月内）。"""
    results: list[tuple[str, int]] = []
    for pattern, multiplier in _REL_DATE_PATTERNS:
        for match in pattern.finditer(text):
            days = int(float(match.group(1)) * multiplier)
            results.append((match.group(0), days))
    return results


def _build_date_node(
    *,
    date_text: str,
    parsed_date: str | None,
    clause_type: str,
    clause_id: str,
    section_ref: str,
    context: str,
    relative_days: int | None = None,
) -> dict[str, Any]:
    """构建标准化时间节点。"""
    # 推断节点类型
    node_type = _infer_node_type_from_clause(clause_type, context)
    preset = NODE_TYPE_PRESET.get(node_type, "regular")

    return {
        "node_id": f"NODE-{uuid4().hex[:6].upper()}",
        "type": node_type,
        "date_text": date_text,
        "parsed_date": parsed_date,
        "relative_days": relative_days,
        "clause_id": clause_id,
        "clause_type": clause_type,
        "section_ref": section_ref,
        "context": context[:_NODE_CONTEXT_MAX],
        "status": NODE_STATUS_PENDING,
        "reminder_preset": preset,
        "responsible": None,
    }


def _infer_node_type_from_clause(clause_type: str, context: str) -> str:
    """根据条款类型和上下文推断时间节点类型。"""
    if clause_type in _CLAUSE_TO_NODE_TYPE:
        return _CLAUSE_TO_NODE_TYPE[clause_type]

    for node_type, keywords in _NODE_TYPE_KEYWORDS.items():
        if any(kw in context for kw in keywords):
            return node_type

    return "其他节点"


# ── 日程联动 ──────────────────────────────────────────────────

def generate_schedule(
    nodes: list[dict[str, Any]],
    config: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """
    根据时间节点生成日程联动规则。

    为每个节点生成对应的提醒日程，包含多个提醒时间点。
    """
    schedules: list[dict[str, Any]] = []

    for node in nodes:
        preset_name = node.get("reminder_preset", "regular")
        preset = REMINDER_PRESETS.get(preset_name, REMINDER_PRESETS["regular"])

        parsed_date = node.get("parsed_date")
        if not parsed_date:
            # 相对日期无法生成确切日程，标记为待确认
            schedules.append({
                "schedule_id": f"SCH-{uuid4().hex[:6].upper()}",
                "node_id": node["node_id"],
                "node_type": node["type"],
                "date_text": node["date_text"],
                "status": "NEEDS_CONFIRMATION",
                "reminders": [],
                "note": "相对日期，需确认基准日后生成具体日程",
            })
            continue

        # 解析目标日期
        try:
            target_date = datetime.strptime(parsed_date, "%Y-%m-%d")
        except ValueError:
            continue

        # 生成提醒列表
        reminders: list[dict[str, Any]] = []
        for days_before in preset["days_before"]:
            reminder_date = target_date - timedelta(days=days_before)
            reminders.append({
                "reminder_date": reminder_date.strftime("%Y-%m-%d"),
                "days_before": days_before,
                "label": f"提前{days_before}天" if days_before > 0 else "当天",
                "channels": ["SYSTEM", "EMAIL"],
            })

        schedules.append({
            "schedule_id": f"SCH-{uuid4().hex[:6].upper()}",
            "node_id": node["node_id"],
            "node_type": node["type"],
            "target_date": parsed_date,
            "preset": preset_name,
            "preset_label": preset["label"],
            "responsible": node.get("responsible"),
            "clause_id": node.get("clause_id"),
            "reminders": reminders,
            "overdue_rules": _build_overdue_rules(target_date),
            "status": "ACTIVE",
        })

    logger.info("生成日程规则: %d 条", len(schedules))
    return schedules


def _build_overdue_rules(target_date: datetime) -> list[dict[str, Any]]:
    """构建逾期预警规则。"""
    rules: list[dict[str, Any]] = []
    for level in OVERDUE_LEVELS:
        overdue_date = target_date + timedelta(days=level["days"])
        rules.append({
            "trigger_date": overdue_date.strftime("%Y-%m-%d"),
            "overdue_days": level["days"],
            "color": level["color"],
            "label": level["label"],
            "escalate": level["escalate"],
        })
    return rules


# ── 履约跟踪台账 ──────────────────────────────────────────────

def build_compliance_ledger(
    clauses_data: dict[str, Any],
    date_nodes: list[dict[str, Any]],
) -> dict[str, Any]:
    """
    建立履约跟踪台账。

    将条款数据与时间节点关联，生成可持续跟踪的履约台账。
    """
    clauses = clauses_data.get("clauses", [])
    # 需要跟踪的条款类型
    tracked_types = {
        "对赌条款", "回购条款", "投资款相关", "股权相关",
        "知情权条款", "反担保条款",
    }

    ledger_items: list[dict[str, Any]] = []
    for clause in clauses:
        if clause.get("type") not in tracked_types:
            continue

        # 关联时间节点
        related_nodes = [
            n for n in date_nodes
            if n.get("clause_id") == clause.get("clause_id")
        ]

        ledger_items.append({
            "ledger_id": f"LED-{uuid4().hex[:6].upper()}",
            "clause_id": clause.get("clause_id"),
            "clause_type": clause.get("type"),
            "clause_summary": clause.get("original_text", "")[:_NODE_CONTEXT_MAX],
            "section_ref": clause.get("section_ref"),
            "status": "进行中",
            "progress": 0,
            "related_nodes": [n["node_id"] for n in related_nodes],
            "tracking_records": [],
            "alerts": [],
            "evidence": [],
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
        })

    ledger: dict[str, Any] = {
        "ledger_id": f"LEDGER-{uuid4().hex[:6].upper()}",
        "agreement_id": clauses_data.get("agreement_id", ""),
        "parties": clauses_data.get("parties", {}),
        "created_at": datetime.now().isoformat(),
        "items": ledger_items,
        "summary": {
            "total_tracked": len(ledger_items),
            "completed": 0,
            "in_progress": len(ledger_items),
            "upcoming": 0,
            "overdue": 0,
            "alerts": 0,
        },
    }

    logger.info("建立履约台账: %d 项跟踪条款", len(ledger_items))
    return ledger


def update_tracking_record(
    ledger: dict[str, Any],
    ledger_item_id: str,
    record: dict[str, Any],
) -> dict[str, Any]:
    """
    更新履约跟踪记录。

    向指定台账项添加新的跟踪记录。
    """
    for item in ledger.get("items", []):
        if item["ledger_id"] == ledger_item_id:
            record["record_id"] = f"REC-{uuid4().hex[:6].upper()}"
            record["recorded_at"] = datetime.now().isoformat()
            item["tracking_records"].append(record)
            item["updated_at"] = datetime.now().isoformat()

            # 更新进度
            if record.get("progress") is not None:
                item["progress"] = record["progress"]
            if record.get("status"):
                item["status"] = record["status"]
            break

    return ledger


def add_alert(
    ledger: dict[str, Any],
    ledger_item_id: str,
    alert: dict[str, Any],
) -> dict[str, Any]:
    """
    添加风险预警。
    """
    for item in ledger.get("items", []):
        if item["ledger_id"] == ledger_item_id:
            alert["alert_id"] = f"ALT-{uuid4().hex[:6].upper()}"
            alert["created_at"] = datetime.now().isoformat()
            alert["status"] = "待跟踪"
            item["alerts"].append(alert)
            ledger["summary"]["alerts"] += 1
            break

    return ledger


# ── 报告生成 ──────────────────────────────────────────────────

def generate_report(ledger: dict[str, Any]) -> str:
    """生成履约跟踪报告（Markdown 格式）。"""
    items = ledger.get("items", [])
    summary = ledger.get("summary", {})
    parties = ledger.get("parties", {})

    lines: list[str] = [
        "# 投后条款履约跟踪报告",
        "",
        f"> 报告生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"> 被投企业：{parties.get('investee', {}).get('name', '未知')}",
        f"> 关联协议：{ledger.get('agreement_id', '未知')}",
        "",
        "---",
        "",
        "## 一、履约跟踪总览",
        "",
        "| 指标 | 数值 |",
        "|-----|------|",
        f"| 跟踪条款总数 | {summary.get('total_tracked', 0)} |",
        f"| 已完成 | {summary.get('completed', 0)} |",
        f"| 进行中 | {summary.get('in_progress', 0)} |",
        f"| 即将到期 | {summary.get('upcoming', 0)} |",
        f"| 逾期 | {summary.get('overdue', 0)} |",
        f"| 风险预警 | {summary.get('alerts', 0)} |",
        "",
        "---",
        "",
        "## 二、核心条款履约详情",
        "",
    ]

    for item in items:
        lines.extend([
            f"### {item['clause_type']}（{item['ledger_id']}）",
            "",
            f"- **状态**: {item['status']}",
            f"- **进度**: {item['progress']}%",
            f"- **条款摘要**: {item['clause_summary'][:100]}...",
            "",
        ])

        # 跟踪记录
        if item["tracking_records"]:
            lines.extend([
                "**跟踪记录：**",
                "",
                "| 时间 | 内容 | 记录人 |",
                "|-----|------|-------|",
            ])
            for rec in item["tracking_records"]:
                lines.append(
                    f"| {rec.get('recorded_at', '')[:10]} | "
                    f"{rec.get('content', '')} | "
                    f"{rec.get('recorder', '')} |"
                )
            lines.append("")

        # 风险预警
        if item["alerts"]:
            lines.extend([
                "**风险预警：**",
                "",
                "| 预警事项 | 级别 | 状态 |",
                "|---------|------|------|",
            ])
            for alert in item["alerts"]:
                lines.append(
                    f"| {alert.get('description', '')} | "
                    f"{alert.get('level', '')} | "
                    f"{alert.get('status', '')} |"
                )
            lines.append("")

    lines.extend([
        "---",
        "",
        "> 本报告由投前助手智能体自动生成，履约跟踪数据应以实际签署的协议文本和业务系统记录为准。",
    ])

    return "\n".join(lines)


# ── CLI 入口 ──────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="履约跟踪工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # extract-dates 命令
    p_dates = subparsers.add_parser("extract-dates", help="提取时间节点")
    p_dates.add_argument("--input", required=True, help="已提取条款的 JSON 路径")
    p_dates.add_argument("--output", required=True, help="输出 JSON 路径")

    # generate-schedule 命令
    p_sched = subparsers.add_parser("generate-schedule", help="生成日程联动配置")
    p_sched.add_argument("--input", required=True, help="时间节点 JSON 路径")
    p_sched.add_argument("--reminder-config", help="提醒配置路径")
    p_sched.add_argument("--output", required=True, help="输出 JSON 路径")

    # track 命令
    p_track = subparsers.add_parser("track", help="建立履约跟踪台账")
    p_track.add_argument("--input", required=True, help="已提取条款的 JSON 路径")
    p_track.add_argument("--dates", required=True, help="时间节点 JSON 路径")
    p_track.add_argument("--output", required=True, help="输出 JSON 路径")

    # report 命令
    p_report = subparsers.add_parser("report", help="生成履约跟踪报告")
    p_report.add_argument("--input", required=True, help="履约台账 JSON 路径")
    p_report.add_argument("--output", required=True, help="输出 Markdown 路径")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    if args.command == "extract-dates":
        with open(args.input, "r", encoding="utf-8") as f:
            clauses_data = json.load(f)
        nodes = extract_dates(clauses_data)
        _write_json(nodes, args.output)
        print(f"✅ 提取时间节点: {len(nodes)} 个 → {args.output}")

    elif args.command == "generate-schedule":
        with open(args.input, "r", encoding="utf-8") as f:
            nodes = json.load(f)
        schedules = generate_schedule(nodes)
        _write_json(schedules, args.output)
        print(f"✅ 生成日程规则: {len(schedules)} 条 → {args.output}")

    elif args.command == "track":
        with open(args.input, "r", encoding="utf-8") as f:
            clauses_data = json.load(f)
        with open(args.dates, "r", encoding="utf-8") as f:
            date_nodes = json.load(f)
        ledger = build_compliance_ledger(clauses_data, date_nodes)
        _write_json(ledger, args.output)
        print(f"✅ 建立履约台账: {ledger['summary']['total_tracked']} 项 → {args.output}")

    elif args.command == "report":
        with open(args.input, "r", encoding="utf-8") as f:
            ledger = json.load(f)
        report = generate_report(ledger)
        os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"✅ 生成履约报告 → {args.output}")


def _write_json(data: Any, path: str) -> None:
    """写入 JSON 文件。"""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    main()
