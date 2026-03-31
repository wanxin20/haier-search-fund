"""投资标的筛选报告与可视化生成工具。

使用方式：
    # 生成推荐名单报告
    python report_generator.py report --data advanced_result.json --top 25 --output report.md

    # 生成评分雷达图
    python report_generator.py radar --data advanced_result.json --top 10 --output radar_charts/

    # 生成筛选漏斗图
    python report_generator.py funnel --data advanced_result.json --output funnel.png

    # 生成评分分布图
    python report_generator.py distribution --data advanced_result.json --output distribution.png
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


# ── 维度标签常量 ──────────────────────────────────────────────────

ENTERPRISE_DIMENSIONS: dict[str, tuple[str, int]] = {
    "operation": ("经营能力", 12),
    "industry_position": ("行业地位", 12),
    "financial_health": ("财务健康", 12),
    "growth_potential": ("成长潜力", 12),
    "compliance": ("合规性", 12),
}

TECHNOLOGY_DIMENSIONS: dict[str, tuple[str, int]] = {
    "rd_capability": ("技术研发能力", 9),
    "tech_barrier": ("技术壁垒", 9),
    "tech_landing": ("技术落地能力", 6),
    "tech_layout": ("技术布局能力", 6),
}


def _init_matplotlib():
    """初始化 matplotlib 并返回 plt 模块，未安装则返回 None。"""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        plt.rcParams["font.family"] = "SimHei"
        plt.rcParams["axes.unicode_minus"] = False
        return plt
    except ImportError:
        print("⚠️ matplotlib 未安装，跳过图表生成")
        return None


# ── 报告生成 ────────────────────────────────────────────────────

def generate_report(
    data: dict[str, Any],
    top_n: int = 25,
    template_path: str | None = None,
) -> str:
    """生成投资标的筛选报告（Markdown 格式）。"""
    track = data.get("track", "未指定赛道")
    passed = data.get("passed", [])
    eliminated = data.get("eliminated", [])
    initial_total = data.get("initial_total", 0)
    initial_passed = data.get("initial_passed", 0)
    screened_at = data.get("screened_at", datetime.now(timezone.utc).isoformat())

    top_companies = passed[:top_n]

    # 评分统计
    if top_companies:
        total_scores = [c.get("total_score", 0) for c in top_companies]
        enterprise_scores = [c.get("enterprise_score", 0) for c in top_companies]
        tech_scores = [c.get("technology_score", 0) for c in top_companies]
        coop_scores = [c.get("cooperation_score", 0) for c in top_companies]
    else:
        total_scores = enterprise_scores = tech_scores = coop_scores = [0]

    report_lines = [
        f"# {track} 赛道投资标的筛选报告\n",
        f"> 报告日期：{datetime.now().strftime('%Y-%m-%d')} | 筛选赛道：{track}\n",
        "---\n",
        "## 一、筛选概要\n",
        "| 项目 | 数据 |",
        "|------|------|",
        f"| 目标赛道 | {track} |",
        f"| 企业池总数 | {initial_total} 家 |",
        f"| 初筛通过 | {initial_passed} 家 |",
        f"| 复筛通过 | {len(passed)} 家 |",
        f"| 最终推荐 | {min(top_n, len(passed))} 家 |",
        "",
        "---\n",
        "## 二、筛选漏斗\n",
        "```",
        f"赛道企业池: {initial_total} 家",
        f"    ↓ 初筛淘汰 {initial_total - initial_passed} 家",
        f"初筛通过: {initial_passed} 家 (留存率 {round(initial_passed / initial_total * 100, 1) if initial_total > 0 else 0}%)",
        f"    ↓ 复筛淘汰 {len(eliminated)} 家",
        f"终选名单: {len(passed)} 家 (留存率 {round(len(passed) / initial_passed * 100, 1) if initial_passed > 0 else 0}%)",
        "```\n",
    ]

    # 淘汰原因分布
    elimination_summary = data.get("elimination_summary", {})
    if elimination_summary:
        report_lines.extend([
            "### 复筛淘汰原因分布\n",
            "| 淘汰原因 | 企业数量 |",
            "|----------|----------|",
        ])
        for reason, count in elimination_summary.items():
            report_lines.append(f"| {reason} | {count} |")
        report_lines.append("")

    # 评分分布
    report_lines.extend([
        "---\n",
        "## 三、评分分布\n",
        "| 统计指标 | 综合得分 | 企业模型 | 技术模型 | 集团合作 |",
        "|----------|----------|----------|----------|----------|",
        f"| 平均分 | {round(statistics.mean(total_scores), 1)} | {round(statistics.mean(enterprise_scores), 1)} | {round(statistics.mean(tech_scores), 1)} | {round(statistics.mean(coop_scores), 1)} |",
        f"| 中位数 | {round(statistics.median(total_scores), 1)} | {round(statistics.median(enterprise_scores), 1)} | {round(statistics.median(tech_scores), 1)} | {round(statistics.median(coop_scores), 1)} |",
        f"| 最高分 | {max(total_scores)} | {max(enterprise_scores)} | {max(tech_scores)} | {max(coop_scores)} |",
        f"| 最低分 | {min(total_scores)} | {min(enterprise_scores)} | {min(tech_scores)} | {min(coop_scores)} |",
        "",
    ])

    # 推荐名单
    report_lines.extend([
        "---\n",
        f"## 四、重点优势企业推荐名单（TOP{min(top_n, len(passed))}）\n",
        "| 排名 | 企业名称 | 综合得分 | 企业得分 | 技术得分 | 集团合作 | 合作层级 |",
        "|------|----------|----------|----------|----------|----------|----------|",
    ])

    for company in top_companies:
        rank = company.get("rank", "-")
        name = company.get("company_name", "未知")
        total = company.get("total_score", 0)
        enterprise = company.get("enterprise_score", 0)
        tech = company.get("technology_score", 0)
        coop = company.get("cooperation_score", 0)
        coop_level = company.get("cooperation_level", "-")
        report_lines.append(f"| {rank} | {name} | {total} | {enterprise} | {tech} | {coop} | {coop_level} |")

    # 企业详细评分卡
    report_lines.extend([
        "",
        "---\n",
        "## 五、企业详细评分卡\n",
    ])

    for company in top_companies[:10]:  # 详细展示前 10 家
        name = company.get("company_name", "未知")
        total = company.get("total_score", 0)
        report_lines.extend([
            f"### {name}（综合得分：{total} 分）\n",
        ])

        # 企业模型维度
        e_dims = company.get("enterprise_dimensions", {})
        if e_dims:
            report_lines.extend([
                "**企业评价维度：**\n",
                "| 维度 | 得分 | 满分 |",
                "|------|------|------|",
            ])
            for key, (label, max_s) in ENTERPRISE_DIMENSIONS.items():
                score = e_dims.get(key, "-")
                report_lines.append(f"| {label} | {score} | {max_s} |")
            report_lines.append("")

        # 技术模型维度
        t_dims = company.get("technology_dimensions", {})
        if t_dims:
            report_lines.extend([
                "**技术评价维度：**\n",
                "| 维度 | 得分 | 满分 |",
                "|------|------|------|",
            ])
            for key, (label, max_s) in TECHNOLOGY_DIMENSIONS.items():
                score = t_dims.get(key, "-")
                report_lines.append(f"| {label} | {score} | {max_s} |")
            report_lines.append("")

        # 集团合作
        coop_level = company.get("cooperation_level", "")
        coop_score = company.get("cooperation_score", 0)
        if coop_level:
            report_lines.append(f"**集团合作：** {coop_level}（{coop_score} 分）\n")

        report_lines.append("---\n")

    # 数据来源与免责
    report_lines.extend([
        "## 六、数据来源与免责\n",
        f"> **报告生成时间：** {screened_at}",
        "> **数据来源：** 鲸准、企查查、国家知识产权局、上市公司公告、集团内部数据库",
        "> **免责声明：** 本报告基于公开信息与量化模型生成，仅供内部投研参考，不构成投资建议。",
    ])

    return "\n".join(report_lines)


# ── 可视化 ────────────────────────────────────────────────────────

def generate_radar_chart(company: dict[str, Any], output_path: str) -> None:
    """生成单企业评分雷达图。"""
    import math

    plt = _init_matplotlib()
    if plt is None:
        return

    e_dims = company.get("enterprise_dimensions", {})
    t_dims = company.get("technology_dimensions", {})

    # 从常量构建雷达维度，归一化到 0-10 便于对比
    labels: list[str] = []
    values: list[float] = []
    for key, (label, max_score) in {**ENTERPRISE_DIMENSIONS, **TECHNOLOGY_DIMENSIONS}.items():
        dims = e_dims if key in ENTERPRISE_DIMENSIONS else t_dims
        if key in dims:
            labels.append(label)
            values.append(round(dims[key] / max_score * 10, 1))

    if not labels:
        return

    n = len(labels)
    angles = [2 * math.pi * i / n for i in range(n)]
    values_closed = values + [values[0]]
    angles_closed = angles + [angles[0]]

    fig, ax = plt.subplots(figsize=(10, 10), subplot_kw=dict(polar=True))
    ax.plot(angles_closed, values_closed, "o-", linewidth=2, color="#2563eb")
    ax.fill(angles_closed, values_closed, alpha=0.25, color="#2563eb")
    ax.set_thetagrids([a * 180 / math.pi for a in angles], labels, fontsize=11)
    ax.set_ylim(0, 10)
    ax.set_title(f"{company.get('company_name', '未知')} — 评分雷达图", fontsize=16, pad=20)

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"  📊 雷达图已生成: {output_path}")


def generate_funnel_chart(data: dict[str, Any], output_path: str) -> None:
    """生成筛选漏斗图。"""
    plt = _init_matplotlib()
    if plt is None:
        return

    initial_total = data.get("initial_total", 0)
    initial_passed = data.get("initial_passed", 0)
    final_passed = data.get("passed_count", 0)

    stages = ["赛道企业池", "初筛通过", "终选名单"]
    counts = [initial_total, initial_passed, final_passed]
    colors = ["#60a5fa", "#2563eb", "#1a365d"]

    fig, ax = plt.subplots(figsize=(12, 8))

    max_width = max(counts) if max(counts) > 0 else 1
    for i, (stage, count, color) in enumerate(zip(stages, counts, colors)):
        width = count / max_width * 100
        left = (100 - width) / 2
        ax.barh(len(stages) - 1 - i, width, left=left, height=0.6, color=color, edgecolor="white")
        ax.text(50, len(stages) - 1 - i, f"{stage}\n{count} 家", ha="center", va="center",
                fontsize=14, fontweight="bold", color="white")

    ax.set_xlim(0, 100)
    ax.set_ylim(-0.5, len(stages) - 0.5)
    ax.axis("off")
    ax.set_title("投资标的筛选漏斗", fontsize=16, fontweight="bold", pad=20)

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"📊 漏斗图已生成: {output_path}")


def generate_distribution_chart(data: dict[str, Any], output_path: str) -> None:
    """生成评分分布图（直方图）。"""
    plt = _init_matplotlib()
    if plt is None:
        return

    passed = data.get("passed", [])
    if not passed:
        print("⚠️ 无通过企业数据，跳过分布图生成")
        return

    scores = [c.get("total_score", 0) for c in passed]
    avg = statistics.mean(scores)
    med = statistics.median(scores)

    fig, ax = plt.subplots(figsize=(14, 8))
    ax.hist(scores, bins=20, color="#2563eb", edgecolor="white", alpha=0.8)
    ax.axvline(avg, color="#dc2626", linestyle="--", linewidth=2, label=f"平均分: {avg:.1f}")
    ax.axvline(med, color="#f59e0b", linestyle="--", linewidth=2, label=f"中位数: {med:.1f}")
    ax.set_xlabel("综合得分", fontsize=12)
    ax.set_ylabel("企业数量", fontsize=12)
    ax.set_title("终选企业综合得分分布", fontsize=16, fontweight="bold")
    ax.legend(fontsize=12)

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches="tight")
    plt.close()
    print(f"📊 分布图已生成: {output_path}")


# ── CLI 入口 ────────────────────────────────────────────────────

def cmd_report(args: argparse.Namespace) -> None:
    """生成推荐名单报告。"""
    data = _load_json(args.data)
    report = generate_report(data, top_n=args.top, template_path=args.template)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(report)

    print(f"✅ 报告已生成: {output_path}")


def cmd_radar(args: argparse.Namespace) -> None:
    """生成评分雷达图。"""
    data = _load_json(args.data)
    passed = data.get("passed", [])
    top_companies = passed[:args.top]

    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    for i, company in enumerate(top_companies, 1):
        name = company.get("company_name", f"company_{i}")
        safe_name = "".join(c if c.isalnum() else "_" for c in name)
        output_path = output_dir / f"radar_{safe_name}.png"
        generate_radar_chart(company, str(output_path))

    print(f"✅ 雷达图生成完成，共 {len(top_companies)} 张")


def cmd_funnel(args: argparse.Namespace) -> None:
    """生成筛选漏斗图。"""
    data = _load_json(args.data)
    generate_funnel_chart(data, args.output)


def cmd_distribution(args: argparse.Namespace) -> None:
    """生成评分分布图。"""
    data = _load_json(args.data)
    generate_distribution_chart(data, args.output)


def _load_json(path: str) -> dict[str, Any]:
    """加载 JSON 文件。"""
    p = Path(path)
    if not p.exists():
        print(f"文件不存在: {path}")
        sys.exit(1)
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def main() -> None:
    """命令行入口。"""
    parser = argparse.ArgumentParser(description="投资标的筛选报告与可视化生成工具")
    subparsers = parser.add_subparsers(dest="command", help="生成命令")

    # report
    p_report = subparsers.add_parser("report", help="生成推荐名单报告")
    p_report.add_argument("--data", required=True, help="复筛结果 JSON")
    p_report.add_argument("--top", type=int, default=25, help="推荐 TOP N 企业")
    p_report.add_argument("--template", default=None, help="报告模板路径")
    p_report.add_argument("--output", required=True, help="输出报告路径")
    p_report.set_defaults(func=cmd_report)

    # radar
    p_radar = subparsers.add_parser("radar", help="生成评分雷达图")
    p_radar.add_argument("--data", required=True, help="复筛结果 JSON")
    p_radar.add_argument("--top", type=int, default=10, help="TOP N 企业")
    p_radar.add_argument("--output", required=True, help="输出目录")
    p_radar.set_defaults(func=cmd_radar)

    # funnel
    p_funnel = subparsers.add_parser("funnel", help="生成筛选漏斗图")
    p_funnel.add_argument("--data", required=True, help="复筛结果 JSON")
    p_funnel.add_argument("--output", required=True, help="输出文件路径")
    p_funnel.set_defaults(func=cmd_funnel)

    # distribution
    p_dist = subparsers.add_parser("distribution", help="生成评分分布图")
    p_dist.add_argument("--data", required=True, help="复筛结果 JSON")
    p_dist.add_argument("--output", required=True, help="输出文件路径")
    p_dist.set_defaults(func=cmd_distribution)

    args = parser.parse_args()
    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(1)
    args.func(args)


if __name__ == "__main__":
    main()
