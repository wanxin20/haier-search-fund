"""
提醒生成工具 — 重要事件提醒配置、提醒生成、综合报告输出。

支持命令：
  configure — 配置提醒规则
  generate  — 生成提醒日程
  report    — 生成综合分析报告

依赖：pandas, jinja2
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import sys
from datetime import datetime
from typing import Any
from uuid import uuid4

logger = logging.getLogger(__name__)


# ── 常量 ──────────────────────────────────────────────────────

# 提醒场景类型
REMINDER_SCENES: dict[str, dict[str, Any]] = {
    "clause_expiry": {
        "label": "关键条款到期提醒",
        "priority": "HIGH",
        "color": "#dc2626",
        "templates": {
            "对赌到期": "'{company}'业绩对赌条款将于{days}天后到期，请准备评估对赌完成情况。",
            "回购期限": "'{company}'回购条款将于{days}天后到期，请及时跟进回购意向。",
            "投资款支付": "'{company}'投资款第{n}期支付节点将于{days}天后到期，请确认资金准备情况。",
            "股权解锁": "'{company}'股权解锁节点将于{days}天后到达，请关注股权结构变化。",
        },
    },
    "important": {
        "label": "重要事项提醒",
        "priority": "MEDIUM",
        "color": "#f97316",
        "templates": {
            "季度走访": "请安排对'{company}'的季度走访和高管访谈，了解最新经营情况。",
            "信息披露": "'{company}'的{report_type}提交截止日为{deadline}，请关注提交情况。",
            "投后管理": "'{company}'投后管理计划中的'{task}'即将到期，请安排执行。",
        },
    },
    "risk": {
        "label": "风险事项提醒",
        "priority": "HIGH",
        "color": "#dc2626",
        "templates": {
            "财务指标下滑": "'{company}'连续{n}个季度{metric}为负/下滑，请注意潜在的财务风险。",
            "非主业退出": "非主业类行业项目需逐渐退出，请及时关注{projects}项目。",
            "合规风险": "'{company}'涉及{risk_type}合规风险，请及时评估影响。",
        },
    },
    "exit": {
        "label": "退出提醒",
        "priority": "MEDIUM",
        "color": "#f97316",
        "templates": {
            "IPO条件": "'{company}'已符合IPO申报条件，建议评估退出时机。",
            "行业并购": "'{company}'所在行业近期出现并购活跃信号，建议关注退出窗口。",
            "基金到期": "基金存续期将于{days}天后到期，请加速推进{company}退出安排。",
        },
    },
    "major_event": {
        "label": "上市公司重大事项",
        "priority": "HIGH",
        "color": "#dc2626",
        "templates": {
            "重大资产重组": "'{company}'涉及重大资产重组，请关注{node}节点合规要求。",
            "关联交易": "'{company}'涉及关联交易，{node}节点即将到来，请确保合规审批。",
            "对外担保": "'{company}'涉及对外担保，请关注{node}节点监管要求。",
        },
    },
}

# 上市公司重大事项流程节点
MAJOR_EVENT_NODES: dict[str, list[str]] = {
    "重大资产重组": [
        "停牌申请",
        "董事会决议",
        "股东大会通知（提前15日）",
        "股东大会表决",
        "监管沟通/审批",
        "信息披露（公告日）",
        "复牌",
    ],
    "关联交易": [
        "关联关系认定",
        "独立董事意见",
        "董事会审议",
        "股东大会审议（如需）",
        "信息披露",
    ],
    "对外担保": [
        "担保事项审议",
        "董事会决议",
        "股东大会决议（如需）",
        "信息披露",
        "担保合同签署",
    ],
}

# 场景 → 默认接收人
_DEFAULT_RECIPIENTS: dict[str, list[str]] = {
    "clause_expiry": ["投资经理", "风控人员"],
    "important": ["投资经理"],
    "risk": ["投资经理", "风控人员"],
    "exit": ["投资经理", "投资总监"],
    "major_event": ["投资经理", "法务", "合规"],
}

# 优先级排序权重
_PRIORITY_ORDER: dict[str, int] = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}


# ── 提醒规则配置 ──────────────────────────────────────────────

def configure_reminders(
    company: str,
    scene_types: list[str],
) -> dict[str, Any]:
    """根据指定的场景类型和被投企业，生成完整的提醒规则配置。"""
    rules: dict[str, Any] = {
        "config_id": f"CFG-{uuid4().hex[:6].upper()}",
        "company": company,
        "created_at": datetime.now().isoformat(),
        "scenes": [],
    }

    for scene_type in scene_types:
        scene_config = REMINDER_SCENES.get(scene_type)
        if not scene_config:
            logger.warning("未知的提醒场景类型: %s", scene_type)
            continue

        scene: dict[str, Any] = {
            "type": scene_type,
            "label": scene_config["label"],
            "priority": scene_config["priority"],
            "color": scene_config["color"],
            "enabled": True,
            "triggers": [],
        }

        # 为每个模板创建触发器
        for trigger_type, template in scene_config["templates"].items():
            trigger: dict[str, Any] = {
                "trigger_id": f"TRG-{uuid4().hex[:6].upper()}",
                "type": trigger_type,
                "template": template,
                "channels": ["SYSTEM", "EMAIL"],
                "recipients": _get_default_recipients(scene_type),
                "enabled": True,
            }

            # 上市公司重大事项需要附加流程节点
            if scene_type == "major_event" and trigger_type in MAJOR_EVENT_NODES:
                trigger["process_nodes"] = MAJOR_EVENT_NODES[trigger_type]
                trigger["compliance_check"] = True

            scene["triggers"].append(trigger)

        rules["scenes"].append(scene)

    logger.info("配置提醒规则: %s, %d 个场景", company, len(rules["scenes"]))
    return rules


def _get_default_recipients(scene_type: str) -> list[str]:
    """获取场景的默认接收人列表。"""
    return _DEFAULT_RECIPIENTS.get(scene_type, ["投资经理"])


# ── 提醒生成 ──────────────────────────────────────────────────

def generate_reminders(rules: dict[str, Any]) -> list[dict[str, Any]]:
    """
    根据配置的规则生成提醒列表。

    生成所有场景下的提醒事项，按优先级排序。
    """
    reminders: list[dict[str, Any]] = []
    company = rules.get("company", "")

    for scene in rules.get("scenes", []):
        if not scene.get("enabled", True):
            continue

        for trigger in scene.get("triggers", []):
            if not trigger.get("enabled", True):
                continue

            reminder: dict[str, Any] = {
                "reminder_id": f"REM-{uuid4().hex[:6].upper()}",
                "scene_type": scene["type"],
                "scene_label": scene["label"],
                "trigger_type": trigger["type"],
                "company": company,
                "priority": scene["priority"],
                "color": scene["color"],
                "template": trigger["template"],
                "channels": trigger.get("channels", ["SYSTEM"]),
                "recipients": trigger.get("recipients", []),
                "created_at": datetime.now().isoformat(),
                "status": "ACTIVE",
            }

            # 上市公司重大事项附加流程节点
            if trigger.get("process_nodes"):
                reminder["process_nodes"] = trigger["process_nodes"]
                reminder["compliance_check"] = trigger.get("compliance_check", False)

            reminders.append(reminder)

    reminders.sort(key=lambda r: _PRIORITY_ORDER.get(r.get("priority", "LOW"), 99))

    logger.info("生成提醒: %d 条", len(reminders))
    return reminders


# ── 综合报告 ──────────────────────────────────────────────────

def generate_comprehensive_report(
    clauses_path: str | None = None,
    risks_path: str | None = None,
    dates_path: str | None = None,
) -> str:
    """生成综合分析报告（Markdown 格式），整合条款提取、风险评估、时间节点。"""
    clauses_data: dict[str, Any] = {}
    risks_data: dict[str, Any] = {}
    dates_data: list[dict[str, Any]] = []

    if clauses_path:
        with open(clauses_path, "r", encoding="utf-8") as f:
            clauses_data = json.load(f)

    if risks_path:
        with open(risks_path, "r", encoding="utf-8") as f:
            risks_data = json.load(f)

    if dates_path:
        with open(dates_path, "r", encoding="utf-8") as f:
            dates_data = json.load(f)

    lines: list[str] = []
    parties = clauses_data.get("parties", {})
    lines.extend([
        "# 投资协议关键条款提取报告",
        "",
        f"> 报告生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        f"> 协议类型：{clauses_data.get('agreement_type', '未知')}",
        "",
        "---",
        "",
        "## 一、协议基础信息",
        "",
        "| 项目 | 内容 |",
        "|-----|------|",
        f"| 投资方 | {parties.get('investor', {}).get('name', '—')} |",
        f"| 被投企业 | {parties.get('investee', {}).get('name', '—')} |",
        f"| 签约日期 | {clauses_data.get('signing_date', '—')} |",
        f"| 协议编号 | {clauses_data.get('agreement_id', '—')} |",
        "",
    ])

    # 条款摘要
    clauses = clauses_data.get("clauses", [])
    if clauses:
        lines.extend([
            "---",
            "",
            "## 二、核心条款结构化摘要",
            "",
        ])

        # 按类别分组
        categories: dict[str, list[dict[str, Any]]] = {}
        for clause in clauses:
            cat = clause.get("category", "其他")
            categories.setdefault(cat, []).append(clause)

        for cat_name, cat_clauses in categories.items():
            lines.extend([
                f"### {cat_name}",
                "",
                "| 条款类型 | 章节引用 | 风险等级 | 摘要 |",
                "|---------|---------|---------|------|",
            ])
            for c in cat_clauses:
                risk_icon = {
                    "HIGH": "🔴",
                    "MEDIUM": "🟠",
                    "LOW": "🟡",
                    "NORMAL": "🟢",
                }.get(c.get("risk_level", ""), "—")
                summary = c.get("original_text", "")[:50]
                lines.append(
                    f"| {c.get('type', '')} | {c.get('section_ref', '')} | "
                    f"{risk_icon} | {summary}... |"
                )
            lines.append("")

    # 风险提示
    risk_summary = risks_data.get("risk_summary", {})
    if any(risk_summary.values()):
        lines.extend([
            "---",
            "",
            "## 三、风险提示清单",
            "",
            f"**整体风险等级：{risks_data.get('overall_risk', '未评估')}**",
            "",
            "| 风险等级 | 数量 |",
            "|---------|------|",
            f"| 🔴 高风险 | {risk_summary.get('HIGH', 0)} |",
            f"| 🟠 中风险 | {risk_summary.get('MEDIUM', 0)} |",
            f"| 🟡 低风险 | {risk_summary.get('LOW', 0)} |",
            f"| 🟢 正常 | {risk_summary.get('NORMAL', 0)} |",
            "",
        ])

        # 列出高风险和中风险条款
        risk_clauses = risks_data.get("clauses", [])
        high_risk = [c for c in risk_clauses if c.get("risk_level") == "HIGH"]
        if high_risk:
            lines.extend([
                "### 高风险条款详情",
                "",
            ])
            for c in high_risk:
                lines.extend([
                    f"**{c.get('type', '')}**（{c.get('section_ref', '')}）",
                    "",
                ])
                for detail in c.get("risk_details", []):
                    lines.append(f"- ⚠️ {detail}")
                for suggestion in c.get("risk_suggestions", []):
                    lines.append(f"- 💡 建议：{suggestion}")
                lines.append("")

    # 时间节点
    if dates_data:
        lines.extend([
            "---",
            "",
            "## 四、时间节点一览表",
            "",
            "| 序号 | 节点类型 | 日期 | 状态 | 提醒级别 | 关联条款 |",
            "|-----|---------|------|------|---------|---------|",
        ])
        for i, node in enumerate(dates_data, 1):
            lines.append(
                f"| {i} | {node.get('type', '')} | {node.get('date_text', '')} | "
                f"{node.get('status', '')} | {node.get('reminder_preset', '')} | "
                f"{node.get('clause_type', '')} |"
            )
        lines.append("")

    # 统计
    stats = clauses_data.get("extraction_stats", {})
    if stats:
        lines.extend([
            "---",
            "",
            "## 五、提取统计",
            "",
            "| 指标 | 数值 |",
            "|-----|------|",
            f"| 提取条款总数 | {stats.get('total_clauses', 0)} |",
            f"| 模糊信息数 | {stats.get('fuzzy_count', 0)} |",
            f"| 缺失必填项 | {', '.join(stats.get('missing_required', [])) or '无'} |",
            f"| 时间节点数 | {len(dates_data)} |",
            "",
        ])

    lines.extend([
        "---",
        "",
        "> 本报告由投前助手智能体自动生成，条款提取结果仅供参考，"
        "建议结合法务专业意见进行最终确认。",
    ])

    return "\n".join(lines)


# ── CLI 入口 ──────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="提醒生成工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # configure 命令
    p_config = subparsers.add_parser("configure", help="配置提醒规则")
    p_config.add_argument("--company", required=True, help="被投企业名称")
    p_config.add_argument(
        "--types", required=True,
        help="提醒场景类型（逗号分隔）: clause_expiry,important,risk,exit,major_event",
    )
    p_config.add_argument("--config", help="提醒配置路径")
    p_config.add_argument("--output", required=True, help="输出 JSON 路径")

    # generate 命令
    p_gen = subparsers.add_parser("generate", help="生成提醒日程")
    p_gen.add_argument("--rules", required=True, help="提醒规则 JSON 路径")
    p_gen.add_argument("--output", required=True, help="输出 JSON 路径")

    # report 命令
    p_report = subparsers.add_parser("report", help="生成综合分析报告")
    p_report.add_argument("--clauses", help="已提取条款的 JSON 路径")
    p_report.add_argument("--risks", help="风险评估结果 JSON 路径")
    p_report.add_argument("--dates", help="时间节点 JSON 路径")
    p_report.add_argument("--output", required=True, help="输出 Markdown 路径")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    if args.command == "configure":
        scene_types = [t.strip() for t in args.types.split(",")]
        rules = configure_reminders(args.company, scene_types)
        _write_json(rules, args.output)
        print(f"✅ 配置提醒规则: {args.company}, {len(rules['scenes'])} 个场景 → {args.output}")

    elif args.command == "generate":
        with open(args.rules, "r", encoding="utf-8") as f:
            rules = json.load(f)
        reminders = generate_reminders(rules)
        _write_json(reminders, args.output)
        print(f"✅ 生成提醒: {len(reminders)} 条 → {args.output}")

    elif args.command == "report":
        report = generate_comprehensive_report(
            clauses_path=args.clauses,
            risks_path=args.risks,
            dates_path=args.dates,
        )
        os.makedirs(os.path.dirname(args.output) or ".", exist_ok=True)
        with open(args.output, "w", encoding="utf-8") as f:
            f.write(report)
        print(f"✅ 生成综合报告 → {args.output}")


def _write_json(data: Any, path: str) -> None:
    """写入 JSON 文件。"""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    main()
