"""BP 识别结果输出与报告生成工具 — 结构化报告 + Markdown 报告 + API 输出 + 台账。

使用方式：
    # 生成结构化报告
    python bp_reporter.py report --extracted extracted.json --screening screening_result.json --output bp_report.json

    # 生成台账（批量模式）
    python bp_reporter.py ledger --dir batch_results/ --output bp_ledger.json

    # 生成可读 Markdown 报告
    python bp_reporter.py markdown --extracted extracted.json --screening screening_result.json --output bp_report.md

    # 生成 API 标准化输出
    python bp_reporter.py api-output --extracted extracted.json --screening screening_result.json --output api_response.json
"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from bp_utils import load_json, nested_get, save_json, save_text, utc_now_iso


# ── 等级标签 ──────────────────────────────────────────────────

SCREENING_LEVELS: dict[str, dict[str, str]] = {
    "S": {"label": "优质项目", "action": "重点关注，建议立即跟进"},
    "A": {"label": "良好项目", "action": "建议进一步接触，安排初步沟通"},
    "B": {"label": "待定项目", "action": "需投资经理人工判断，补充信息后再评"},
    "C": {"label": "暂不符合", "action": "暂不符合当前投资标准，可持续跟踪"},
    "D": {"label": "否决项目", "action": "触达否决项，标注原因后归档"},
}


# ── 结构化报告 ────────────────────────────────────────────────

def generate_report(
    extracted: dict[str, Any],
    screening: dict[str, Any],
) -> dict[str, Any]:
    """生成完整结构化报告。"""
    level = screening.get("screening_level", "")
    level_info = SCREENING_LEVELS.get(level, {})

    return {
        "report_version": "1.0",
        "generated_at": utc_now_iso(),
        "bp_file": extracted.get("file_name", ""),
        "file_format": extracted.get("file_format", ""),
        "summary": {
            "company_name": nested_get(extracted, "basic_info.company_name"),
            "industry": nested_get(extracted, "business_info.industry"),
            "sub_track": nested_get(extracted, "business_info.sub_track"),
            "funding_amount": nested_get(extracted, "funding_info.current_funding_amount"),
            "funding_amount_raw": nested_get(extracted, "funding_info.current_funding_amount_raw"),
            "valuation": nested_get(extracted, "funding_info.valuation"),
            "screening_result": screening.get("screening_result", ""),
            "screening_level": level,
            "screening_level_label": level_info.get("label", ""),
            "screening_action": level_info.get("action", ""),
            "completeness_score": screening.get("completeness_score", 0),
        },
        "extracted_data": {
            "basic_info": extracted.get("basic_info", {}),
            "business_info": extracted.get("business_info", {}),
            "market_info": extracted.get("market_info", {}),
            "operation_info": extracted.get("operation_info", {}),
            "financial_info": extracted.get("financial_info", {}),
            "funding_info": extracted.get("funding_info", {}),
            "risk_info": extracted.get("risk_info", {}),
        },
        "completeness": extracted.get("completeness", {}),
        "screening_detail": {
            "result": screening.get("screening_result", ""),
            "level": level,
            "rule_group": screening.get("rule_group_used", ""),
            "veto_triggered": screening.get("veto_rules_triggered", []),
            "admission_passed": screening.get("admission_rules_passed", []),
            "admission_failed": screening.get("admission_rules_failed", []),
            "pending_triggered": screening.get("pending_rules_triggered", []),
        },
    }


# nested_get 已从 bp_utils 导入


# ── Markdown 报告 ────────────────────────────────────────────

def generate_markdown(
    extracted: dict[str, Any],
    screening: dict[str, Any],
) -> str:
    """生成可读 Markdown 报告。"""
    basic = extracted.get("basic_info", {})
    business = extracted.get("business_info", {})
    market = extracted.get("market_info", {})
    operation = extracted.get("operation_info", {})
    financial = extracted.get("financial_info", {})
    funding = extracted.get("funding_info", {})
    risk = extracted.get("risk_info", {})
    completeness = extracted.get("completeness", {})

    level = screening.get("screening_level", "")
    level_info = SCREENING_LEVELS.get(level, {})
    result_map = {"pass": "通过", "veto": "否决", "pending": "待定", "fail": "未通过"}

    lines = [
        f"# BP 识别与初筛报告\n",
        f"> 报告日期：{datetime.now().strftime('%Y-%m-%d')} | "
        f"文件：{extracted.get('file_name', '')} | "
        f"初筛结果：**{result_map.get(screening.get('screening_result', ''), '')}**"
        f"（{level}级 — {level_info.get('label', '')}）\n",
        "---\n",
    ]

    # 一、基本信息
    lines.extend([
        "## 一、项目主体信息\n",
        "| 项目 | 内容 |",
        "|------|------|",
        f"| 项目名称 | {basic.get('project_name') or '未提取'} |",
        f"| 公司名称 | {basic.get('company_name') or '未提取'} |",
        f"| 统一社会信用代码 | {basic.get('credit_code') or '未提取'} |",
        f"| 注册时间 | {basic.get('registered_date') or '未提取'} |",
        f"| 注册地 | {basic.get('registered_location') or '未提取'} |",
        f"| 注册资本 | {_format_capital(basic.get('registered_capital', {}))} |",
        f"| 所属行业 | {business.get('industry') or '未提取'} |",
        f"| 赛道细分 | {business.get('sub_track') or '未提取'} |",
        "",
    ])

    # 核心团队
    core_team = basic.get("core_team", [])
    if core_team:
        lines.extend([
            "### 核心团队\n",
            "| 姓名 | 职位 | 经验等级 |",
            "|------|------|----------|",
        ])
        for member in core_team:
            lines.append(
                f"| {member.get('name') or '未知'} | {member.get('position') or ''} | {member.get('experience_level') or ''} |"
            )
        lines.append("")

    # 二、业务与市场
    lines.extend([
        "---\n",
        "## 二、业务与市场\n",
        "| 项目 | 内容 |",
        "|------|------|",
        f"| 核心产品/服务 | {', '.join(business.get('core_products', [])) or '未提取'} |",
        f"| 商业模式 | {business.get('business_model') or '未提取'} |",
        f"| 目标客群 | {business.get('target_customers') or '未提取'} |",
        f"| 核心竞争力 | {', '.join(business.get('core_competitiveness', [])) or '未提取'} |",
        f"| 市场规模 | {market.get('market_size_raw') or (f'{market.get("market_size_total")}万元' if market.get('market_size_total') else '未提取')} |",
        f"| 增长率 | {f'{market.get("growth_rate")}%' if market.get('growth_rate') else '未提取'} |",
        f"| 竞争格局 | {market.get('competitive_landscape') or '未提取'} |",
        "",
    ])

    # 三、融资信息
    lines.extend([
        "---\n",
        "## 三、融资信息\n",
        "| 项目 | 内容 |",
        "|------|------|",
        f"| 本次融资金额 | {_format_funding(funding)} |",
        f"| 出让股权比例 | {f'{funding.get("equity_dilution")}%' if funding.get('equity_dilution') else '未提取'} |",
        f"| 估值 | {funding.get('valuation_raw') or (f'{funding.get("valuation")}万元' if funding.get('valuation') else '未提取')} |",
        f"| 退出方式 | {funding.get('exit_strategy') or '未提取'} |",
        "",
    ])

    # 四、财务数据
    lines.extend([
        "---\n",
        "## 四、财务关键指标\n",
        "| 指标 | 数值 |",
        "|------|------|",
        f"| 毛利率 | {f'{financial.get("gross_margin")}%' if financial.get('gross_margin') else '未提取'} |",
        f"| 净利率 | {f'{financial.get("net_margin")}%' if financial.get('net_margin') else '未提取'} |",
        f"| 现金流状况 | {financial.get('cashflow_status') or '未提取'} |",
        "",
    ])

    # 五、风险
    risks = risk.get("risks", [])
    if risks:
        lines.extend([
            "---\n",
            "## 五、风险提示\n",
            "| 风险类型 | 描述 | 严重程度 |",
            "|----------|------|----------|",
        ])
        for r in risks:
            lines.append(f"| {r.get('type', '')} | {r.get('description', '')[:80]} | {r.get('severity', '')} |")
        lines.append("")

    # 六、信息完整度
    lines.extend([
        "---\n",
        "## 六、信息完整度\n",
        f"**总分：{completeness.get('total_score', 0)} 分（{completeness.get('level', '')}）**\n",
    ])
    dim_labels = {
        "basic_info": "项目主体基础信息",
        "business_info": "财务/业务核心信息",
        "market_info": "市场分析信息",
        "operation_info": "运营数据信息",
        "financial_info": "财务数据信息",
        "funding_info": "融资相关信息",
        "risk_info": "风险与规划信息",
    }
    dim_scores = completeness.get("dimension_scores", {})
    if dim_scores:
        lines.extend([
            "| 维度 | 完整度 |",
            "|------|--------|",
        ])
        for key, label in dim_labels.items():
            score = dim_scores.get(key, 0)
            lines.append(f"| {label} | {score}% |")
        lines.append("")

    missing = completeness.get("missing_fields", [])
    if missing:
        lines.append(f"\n**缺失字段：** {', '.join(missing)}\n")

    # 七、初筛结果
    lines.extend([
        "---\n",
        "## 七、初筛结果\n",
        "| 项目 | 内容 |",
        "|------|------|",
        f"| 初筛结果 | **{result_map.get(screening.get('screening_result', ''), '')}**（{level}级 — {level_info.get('label', '')}） |",
        f"| 建议动作 | {level_info.get('action', '')} |",
        f"| 使用规则组 | {screening.get('rule_group_used', '')} |",
        "",
    ])

    # 命中规则
    veto = screening.get("veto_rules_triggered", [])
    if veto:
        lines.extend([
            "### 否决项\n",
            "| 规则编号 | 规则描述 | 说明 |",
            "|----------|----------|------|",
        ])
        for r in veto:
            lines.append(f"| {r['rule_id']} | {r['label']} | {r.get('detail', '')} |")
        lines.append("")

    pending = screening.get("pending_rules_triggered", [])
    if pending:
        lines.extend([
            "### 待定项\n",
            "| 规则编号 | 规则描述 | 说明 |",
            "|----------|----------|------|",
        ])
        for r in pending:
            lines.append(f"| {r['rule_id']} | {r['label']} | {r.get('detail', '')} |")
        lines.append("")

    # 免责
    lines.extend([
        "---\n",
        f"> **报告生成时间：** {utc_now_iso()}",
        "> **免责声明：** 本报告基于 BP 文档自动解析生成，提取结果仅供参考，请结合人工核实后做出投资决策。",
    ])

    return "\n".join(lines)


def _format_amount(
    value: float | None = None,
    raw: str | None = None,
    fuzzy: bool = False,
) -> str:
    """格式化金额显示（注册资本/融资金额通用）。"""
    if raw:
        suffix = "（模糊表述）" if fuzzy else ""
        return f"{raw}{suffix}"
    if value:
        return f"{value}万元"
    return "未提取"


def _format_capital(capital: dict[str, Any] | None) -> str:
    if not capital:
        return "未提取"
    return _format_amount(capital.get("value"), capital.get("raw"), capital.get("fuzzy", False))


def _format_funding(funding: dict[str, Any]) -> str:
    return _format_amount(
        funding.get("current_funding_amount"),
        funding.get("current_funding_amount_raw"),
        funding.get("current_funding_amount_fuzzy", False),
    )


# ── 台账生成 ────────────────────────────────────────────────────

def generate_ledger(results: list[dict[str, Any]]) -> dict[str, Any]:
    """生成 BP 管理台账。"""
    ledger_entries = []

    for i, result in enumerate(results, 1):
        entry = {
            "seq": i,
            "bp_file": result.get("bp_file", ""),
            "company_name": result.get("company_name", ""),
            "industry": result.get("industry", ""),
            "screening_result": result.get("screening_result", ""),
            "screening_level": result.get("screening_level", ""),
            "completeness_score": result.get("completeness_score", 0),
            "screened_at": result.get("screened_at", ""),
            "veto_reasons": [r["label"] for r in result.get("veto_rules_triggered", [])],
            "pending_reasons": [r["label"] for r in result.get("pending_rules_triggered", [])],
            "follow_up_status": "待跟进" if result.get("screening_result") == "pass" else "已归档",
        }
        ledger_entries.append(entry)

    level_counts = {}
    for entry in ledger_entries:
        level = entry["screening_level"]
        level_counts[level] = level_counts.get(level, 0) + 1

    return {
        "ledger_version": "1.0",
        "generated_at": utc_now_iso(),
        "total_count": len(ledger_entries),
        "level_distribution": level_counts,
        "entries": ledger_entries,
    }


# ── API 标准化输出 ──────────────────────────────────────────────

def generate_api_output(
    extracted: dict[str, Any],
    screening: dict[str, Any],
) -> dict[str, Any]:
    """生成标准化 API 响应格式。"""
    return {
        "api_version": "1.0",
        "status": "success",
        "timestamp": utc_now_iso(),
        "data": {
            "bp_file": extracted.get("file_name", ""),
            "company_name": nested_get(extracted, "basic_info.company_name"),
            "industry": nested_get(extracted, "business_info.industry"),
            "screening": {
                "result": screening.get("screening_result", ""),
                "level": screening.get("screening_level", ""),
                "completeness_score": screening.get("completeness_score", 0),
            },
            "extracted": {
                "basic_info": extracted.get("basic_info", {}),
                "business_info": extracted.get("business_info", {}),
                "market_info": extracted.get("market_info", {}),
                "operation_info": extracted.get("operation_info", {}),
                "financial_info": extracted.get("financial_info", {}),
                "funding_info": extracted.get("funding_info", {}),
                "risk_info": extracted.get("risk_info", {}),
            },
            "completeness": extracted.get("completeness", {}),
            "screening_detail": {
                "veto_triggered": screening.get("veto_rules_triggered", []),
                "admission_passed": screening.get("admission_rules_passed", []),
                "admission_failed": screening.get("admission_rules_failed", []),
                "pending_triggered": screening.get("pending_rules_triggered", []),
                "rule_group": screening.get("rule_group_used", ""),
            },
        },
    }


# ── CLI 入口 ────────────────────────────────────────────────────

def cmd_report(args: argparse.Namespace) -> None:
    """生成结构化报告。"""
    extracted = load_json(args.extracted)
    screening = load_json(args.screening)
    report = generate_report(extracted, screening)
    save_json(args.output, report)
    print(f"✅ 结构化报告已生成: {args.output}")


def cmd_markdown(args: argparse.Namespace) -> None:
    """生成 Markdown 报告。"""
    extracted = load_json(args.extracted)
    screening = load_json(args.screening)
    md = generate_markdown(extracted, screening)

    save_text(args.output, md)
    print(f"✅ Markdown 报告已生成: {args.output}")


def cmd_ledger(args: argparse.Namespace) -> None:
    """生成 BP 管理台账。"""
    batch_dir = Path(args.dir)
    if not batch_dir.exists():
        print(f"目录不存在: {args.dir}")
        sys.exit(1)

    json_files = list(batch_dir.glob("*.json"))
    results = []
    for f in json_files:
        try:
            data = load_json(str(f))
            # 兼容单个结果和批量结果
            if "results" in data:
                results.extend(data["results"])
            else:
                results.append(data)
        except Exception as e:
            print(f"⚠️ 跳过文件 {f.name}: {e}")

    ledger = generate_ledger(results)
    save_json(args.output, ledger)
    print(f"✅ BP 台账已生成: {args.output}（共 {ledger['total_count']} 条记录）")


def cmd_api_output(args: argparse.Namespace) -> None:
    """生成 API 标准化输出。"""
    extracted = load_json(args.extracted)
    screening = load_json(args.screening)
    output = generate_api_output(extracted, screening)
    save_json(args.output, output)
    print(f"✅ API 输出已生成: {args.output}")


def main() -> None:
    """命令行入口。"""
    parser = argparse.ArgumentParser(description="BP 识别结果输出与报告生成工具")
    subparsers = parser.add_subparsers(dest="command", help="生成命令")

    # report
    p_report = subparsers.add_parser("report", help="生成结构化报告")
    p_report.add_argument("--extracted", required=True, help="提取结果 JSON")
    p_report.add_argument("--screening", required=True, help="初筛结果 JSON")
    p_report.add_argument("--output", required=True, help="输出 JSON 路径")
    p_report.set_defaults(func=cmd_report)

    # markdown
    p_md = subparsers.add_parser("markdown", help="生成 Markdown 报告")
    p_md.add_argument("--extracted", required=True, help="提取结果 JSON")
    p_md.add_argument("--screening", required=True, help="初筛结果 JSON")
    p_md.add_argument("--output", required=True, help="输出 Markdown 路径")
    p_md.set_defaults(func=cmd_markdown)

    # ledger
    p_ledger = subparsers.add_parser("ledger", help="生成 BP 管理台账")
    p_ledger.add_argument("--dir", required=True, help="初筛结果 JSON 目录")
    p_ledger.add_argument("--output", required=True, help="输出 JSON 路径")
    p_ledger.set_defaults(func=cmd_ledger)

    # api-output
    p_api = subparsers.add_parser("api-output", help="生成 API 标准化输出")
    p_api.add_argument("--extracted", required=True, help="提取结果 JSON")
    p_api.add_argument("--screening", required=True, help="初筛结果 JSON")
    p_api.add_argument("--output", required=True, help="输出 JSON 路径")
    p_api.set_defaults(func=cmd_api_output)

    args = parser.parse_args()
    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(1)
    args.func(args)


if __name__ == "__main__":
    main()
