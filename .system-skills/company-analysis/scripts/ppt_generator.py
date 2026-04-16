"""PPT 辅助工具 — 只负责生成 pptx skill 所需的素材。

**PPT 生成本身由 `pptx` skill 负责**（unpack 模板 → 替换 XML → pack），
本脚本只提供 pptx skill 无法完成的两件事：

1. `prepare` —— 从统一数据源 + 风险评分 + 用户补录 → 文本替换映射 JSON（供 pptx skill 使用 Edit 工具替换模板占位符）
2. `gen-equity-chart` —— 调用 matplotlib 生成股权架构 PNG（属于数据可视化，非 pptx 原生能力）

使用方式：
    # 生成文本替换映射 JSON（供 pptx skill unpack 后 Edit 替换）
    python ppt_generator.py prepare --data data/unified_dataset.json \
        --risk analysis/risk_warnings.json --user-inputs user_inputs.json \
        --output output/ppt_text_map.json

    # 生成交易股权架构图 PNG
    python ppt_generator.py gen-equity-chart --data data/unified_dataset.json \
        --type transaction --output dashboard/charts/equity_transaction.png

    # 生成完整股权架构图 PNG
    python ppt_generator.py gen-equity-chart --data ... --type full_panel \
        --output dashboard/charts/equity_full_panel.png
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent))
from _common import get_company_name, init_matplotlib, load_json, write_json  # noqa: E402


COLORS = {
    "internal_entity": "#1E2761",
    "external_entity": "#6B7280",
    "target_entity": "#F97316",
    "new_entity": "#22C55E",
    "dissolving_entity": "#EF4444",
    "navy": "#1E2761",
}


# ── 文本替换映射（供 pptx skill 使用）──────────────────────────

def prepare_text_map(
    data: dict[str, Any],
    risk: dict[str, Any] | None,
    user_inputs: dict[str, Any] | None,
) -> dict[str, dict[str, Any]]:
    """生成 PPT 模板占位符 → 实际内容的替换资料。

    返回结构：
    - `replacements`：key=PPT 模板原样文字（如 "XXXX项目投资决策汇报"），value=替换后文字。
      供 pptx skill unpack 后用 Edit 工具对 `ppt/slides/slide*.xml` 做字符串替换。
    - `dynamic_fields`：额外的数据字段（营收、估值、风险等级等），供 pptx skill
      填充表格单元格或正文动态内容。
    """
    user_inputs = user_inputs or {}
    dims = data.get("dimensions", {})
    basic = dims.get("company_basic", {})
    fin = dims.get("financial_data", {})
    pt = dims.get("patent_tech", {})
    legal = dims.get("legal_compliance", {})
    future = dims.get("future_planning", {})

    company = get_company_name(data)
    domain = user_inputs.get("domain") or "-"
    industry = user_inputs.get("industry") or basic.get("track_name") or "-"
    author = user_inputs.get("author") or "-"

    grade = "-"
    recommendation = "-"
    if risk and isinstance(risk.get("overall"), dict):
        grade = risk["overall"].get("grade", "-")
        recommendation = risk["overall"].get("recommendation", "-")

    return {
        "replacements": {
            "XXXX项目投资决策汇报": f"{company}项目投资决策汇报",
            "领域-行业：XXX-XXX": f"领域-行业：{domain}-{industry}",
            "汇报人：XXX": f"汇报人：{author}",
            "一、为什么买—XXX（简述原因）": f"一、为什么买—{company}（简述原因）",
            "二、买什么—公司名称": f"二、买什么—{company}",
            "三、怎么买—XXXXX（方案简述）": f"三、怎么买—{user_inputs.get('investment_plan_name', '投资方案')}（方案简述）",
            "四、怎么经营—XXXXX（方案简述）": f"四、怎么经营—{user_inputs.get('operation_plan_name', '经营方案')}（方案简述）",
        },
        "dynamic_fields": {
            "company": company,
            "credit_code": basic.get("credit_code", "-"),
            "founded_date": basic.get("founded_date", "-"),
            "track_name": basic.get("track_name", "-"),
            "development_stage": basic.get("development_stage", "-"),
            "revenue": fin.get("revenue", "-"),
            "revenue_yoy": fin.get("revenue_yoy", "-"),
            "net_margin": fin.get("net_margin", "-"),
            "debt_ratio": fin.get("debt_ratio", "-"),
            "gross_margin": fin.get("gross_margin", "-"),
            "operating_cashflow": fin.get("operating_cashflow", "-"),
            "patent_total": pt.get("patent_total", "-"),
            "invention_ratio": pt.get("invention_ratio", "-"),
            "business_status": legal.get("business_status", "-"),
            "litigation_count": len(legal.get("litigation", [])),
            "penalty_count": len(legal.get("penalty", [])),
            "haier_cooperation_projects": future.get("haier_cooperation_projects", "-"),
            "strategy_plan": future.get("strategy_plan", "-"),
            "ipo_plan": future.get("ipo_plan", "-"),
            "grade": grade,
            "investment_recommendation": recommendation,
            "pre_money_valuation": user_inputs.get("pre_money_valuation", "-"),
            "investment_amount": user_inputs.get("investment_amount", "-"),
            "transaction_structure": user_inputs.get("transaction_structure", "-"),
            "bet_targets": user_inputs.get("bet_targets", "-"),
            "investment_timeline": user_inputs.get("investment_timeline", "-"),
            "decision_items": user_inputs.get("decision_items", "-"),
        },
    }


# ── 股权架构图（matplotlib PNG）─────────────────────────────────

def generate_equity_chart(
    data: dict[str, Any],
    chart_type: str,
    output_path: Path,
) -> None:
    """生成交易股权架构图或完整股权架构图 PNG。"""
    plt = init_matplotlib()
    if plt is None:
        sys.exit(1)
    import matplotlib.patches as mpatches

    output_path.parent.mkdir(parents=True, exist_ok=True)
    company_name = get_company_name(data)

    fig, ax = plt.subplots(figsize=(14, 10))
    ax.set_xlim(0, 14)
    ax.set_ylim(0, 10)
    ax.axis("off")

    if chart_type == "transaction":
        _draw_box(ax, 6.5, 9, 1.5, 0.8, "集团控股公司", color=COLORS["internal_entity"])
        _draw_box(ax, 6.5, 7, 1.8, 0.8, "业务板块控股", color=COLORS["internal_entity"])
        _draw_arrow(ax, 7.25, 9, 7.25, 7.8, label="100%")
        _draw_box(ax, 6.5, 4.5, 2, 0.8, f"{company_name}（标的）", color=COLORS["target_entity"])
        _draw_arrow(ax, 7.25, 7, 7.25, 5.3, label="60%")
        _draw_box(ax, 10, 4.5, 1.8, 0.8, "外部股东", color=COLORS["external_entity"])
        _draw_arrow(ax, 10.9, 5.3, 8, 5, label="40%")
        ax.set_title(f"附 1 - {company_name} 交易股权架构", fontsize=16, fontweight="bold", color=COLORS["navy"])

    elif chart_type == "full_panel":
        _draw_box(ax, 6.5, 9, 2, 0.8, "A 业务板块控股", color=COLORS["internal_entity"])
        subs = ["B 公司（销售）", "C 公司（工厂）", "D 公司（研发）", "E 公司（服务）"]
        for i, label in enumerate(subs):
            x = 1.5 + i * 3
            _draw_box(ax, x, 6, 2, 0.8, label, color=COLORS["internal_entity"])
            _draw_arrow(ax, 7, 9, x + 1, 6.8, label="100%")
        _draw_box(ax, 1, 3.5, 2, 0.8, "F 公司（拟新设）", color=COLORS["new_entity"], linestyle="dashed")
        _draw_box(ax, 11, 3.5, 2, 0.8, "G 公司（拟注销）", color=COLORS["dissolving_entity"], linestyle="dashed")
        patches = [
            mpatches.Patch(color=COLORS["internal_entity"], label="集团内部公司"),
            mpatches.Patch(color=COLORS["new_entity"], label="拟新设公司"),
            mpatches.Patch(color=COLORS["dissolving_entity"], label="拟注销公司"),
            mpatches.Patch(color=COLORS["external_entity"], label="外部公司/股东"),
        ]
        ax.legend(handles=patches, loc="lower center", ncol=4, fontsize=11, bbox_to_anchor=(0.5, -0.05))
        ax.set_title(f"附 2 - {company_name} 业务板块完整股权架构", fontsize=16, fontweight="bold", color=COLORS["navy"])
    else:
        print(f"❌ 未知架构图类型：{chart_type}")
        sys.exit(1)

    plt.tight_layout()
    plt.savefig(str(output_path), dpi=150, bbox_inches="tight")
    plt.close()
    print(f"✅ 股权架构图：{output_path}")


def _draw_box(ax, x, y, w, h, text, color="#1E2761", linestyle="solid"):
    # 复用 sys.modules 缓存（generate_equity_chart 已 import mpatches）
    import matplotlib.patches as mpatches
    rect = mpatches.Rectangle((x, y), w, h, linewidth=2, edgecolor=color,
                              facecolor=color, linestyle=linestyle)
    ax.add_patch(rect)
    ax.text(x + w/2, y + h/2, text, ha="center", va="center",
            fontsize=10, color="white", fontweight="bold")


def _draw_arrow(ax, x1, y1, x2, y2, label=""):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="->", color="#333333", lw=1.5))
    if label:
        mid_x, mid_y = (x1 + x2) / 2, (y1 + y2) / 2
        ax.text(mid_x + 0.15, mid_y, label, fontsize=9, color="#333333")


# ── CLI ────────────────────────────────────────────────────────

def cmd_prepare(args: argparse.Namespace) -> None:
    data = load_json(args.data)
    risk = load_json(args.risk) if args.risk else None
    user_inputs = load_json(args.user_inputs) if args.user_inputs else {}
    text_map = prepare_text_map(data, risk, user_inputs)
    write_json(text_map, args.output)
    print(f"✅ 文本替换映射：{args.output}")
    print(f"   下一步：由 pptx skill 使用该映射替换模板占位符")


def cmd_gen_equity_chart(args: argparse.Namespace) -> None:
    data = load_json(args.data)
    generate_equity_chart(data, args.type, Path(args.output))


def main() -> None:
    parser = argparse.ArgumentParser(
        description="PPT 辅助工具（PPT 生成本身由 pptx skill 负责）"
    )
    sub = parser.add_subparsers(dest="command")

    p_p = sub.add_parser("prepare", help="生成文本替换映射 JSON（供 pptx skill 使用）")
    p_p.add_argument("--data", required=True)
    p_p.add_argument("--risk", default=None)
    p_p.add_argument("--user-inputs", default=None)
    p_p.add_argument("--output", required=True)
    p_p.set_defaults(func=cmd_prepare)

    p_e = sub.add_parser("gen-equity-chart", help="生成股权架构图 PNG")
    p_e.add_argument("--data", required=True)
    p_e.add_argument("--type", required=True, choices=["transaction", "full_panel"])
    p_e.add_argument("--output", required=True)
    p_e.set_defaults(func=cmd_gen_equity_chart)

    args = parser.parse_args()
    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(1)
    args.func(args)


if __name__ == "__main__":
    main()
