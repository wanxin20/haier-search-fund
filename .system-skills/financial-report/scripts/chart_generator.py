#!/usr/bin/env python3
"""财务图表生成脚本 — 趋势图、对比图、结构图、雷达图。"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Any

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
except ImportError:
    print("需要安装 matplotlib 和 numpy: pip install matplotlib numpy", file=sys.stderr)
    sys.exit(1)

# ── 中文字体与配色 ────────────────────────────────────────────

plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "WenQuanYi Micro Hei"]
plt.rcParams["axes.unicode_minus"] = False

PALETTE = ["#2563eb", "#10b981", "#f59e0b", "#ef4444", "#6366f1", "#8b5cf6"]
COLOR_PRIMARY = "#2563eb"
COLOR_DANGER = "#ef4444"


def _save_and_close(fig: Any, output_path: str) -> str:
    """统一保存图表并关闭 figure，确保资源释放。"""
    try:
        fig.tight_layout()
        fig.savefig(output_path, dpi=150, bbox_inches="tight")
    finally:
        plt.close(fig)
    return output_path


def generate_trend_chart(
    data: dict[str, list[float]],
    periods: list[str],
    title: str,
    output_path: str,
    ylabel: str = "金额（万元）",
) -> str:
    """生成趋势折线图（多指标叠加）。

    Args:
        data: {"指标名": [值1, 值2, ...], ...}
        periods: ["2023Q1", "2023Q2", ...]
    """
    fig, ax = plt.subplots(figsize=(12, 6))

    for i, (label, values) in enumerate(data.items()):
        color = PALETTE[i % len(PALETTE)]
        ax.plot(periods, values, marker="o", label=label, color=color, linewidth=2)

    ax.set_title(title, fontsize=16, fontweight="bold", pad=15)
    ax.set_ylabel(ylabel, fontsize=12)
    ax.legend(loc="upper left", fontsize=10)
    ax.grid(True, alpha=0.3)
    plt.xticks(rotation=45)
    return _save_and_close(fig, output_path)


def generate_bar_comparison(
    data: dict[str, float],
    title: str,
    output_path: str,
    ylabel: str = "数值",
) -> str:
    """生成柱状对比图（正值蓝色，负值红色）。"""
    labels = list(data.keys())
    values = list(data.values())
    colors = [COLOR_PRIMARY if v >= 0 else COLOR_DANGER for v in values]

    fig, ax = plt.subplots(figsize=(10, 6))
    bars = ax.bar(labels, values, color=colors, width=0.6)

    for bar, val in zip(bars, values):
        y_pos = bar.get_height()
        # 负值标签放在柱底下方，正值放在柱顶上方
        va = "bottom" if val >= 0 else "top"
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            y_pos, f"{val:,.2f}",
            ha="center", va=va, fontsize=9,
        )

    ax.set_title(title, fontsize=16, fontweight="bold", pad=15)
    ax.set_ylabel(ylabel, fontsize=12)
    ax.grid(True, axis="y", alpha=0.3)
    plt.xticks(rotation=45, ha="right")
    return _save_and_close(fig, output_path)


def generate_stacked_bar(
    data: dict[str, list[float]],
    periods: list[str],
    title: str,
    output_path: str,
) -> str:
    """生成分组柱状图（适用于现金流结构等含负值场景）。"""
    fig, ax = plt.subplots(figsize=(10, 6))
    x = np.arange(len(periods))
    n_series = len(data)
    width = 0.8 / max(n_series, 1)

    for i, (label, values) in enumerate(data.items()):
        color = PALETTE[i % len(PALETTE)]
        offset = (i - n_series / 2 + 0.5) * width
        ax.bar(x + offset, values, width, label=label, color=color)

    ax.set_title(title, fontsize=16, fontweight="bold", pad=15)
    ax.set_xticks(x)
    ax.set_xticklabels(periods)
    ax.legend(fontsize=10)
    ax.grid(True, axis="y", alpha=0.3)
    ax.axhline(y=0, color="gray", linewidth=0.5)
    return _save_and_close(fig, output_path)


def generate_radar_chart(
    data: dict[str, float],
    title: str,
    output_path: str,
) -> str:
    """生成雷达图（适用于多维度综合评价，各维度评分 0-100）。"""
    labels = list(data.keys())
    values = list(data.values())
    num_vars = len(labels)

    angles = np.linspace(0, 2 * np.pi, num_vars, endpoint=False).tolist()
    values_plot = values + values[:1]
    angles += angles[:1]

    fig, ax = plt.subplots(figsize=(8, 8), subplot_kw=dict(polar=True))
    ax.plot(angles, values_plot, "o-", linewidth=2, color=COLOR_PRIMARY)
    ax.fill(angles, values_plot, alpha=0.25, color=COLOR_PRIMARY)
    ax.set_xticks(angles[:-1])
    ax.set_xticklabels(labels, fontsize=12)
    ax.set_ylim(0, 100)
    ax.set_title(title, fontsize=16, fontweight="bold", pad=20)
    return _save_and_close(fig, output_path)


def main() -> None:
    parser = argparse.ArgumentParser(description="财务图表生成")
    sub = parser.add_subparsers(dest="command")

    p_trend = sub.add_parser("trend", help="生成趋势图")
    p_trend.add_argument("--data", required=True, help="JSON 数据文件路径")
    p_trend.add_argument("--title", default="财务指标趋势", help="图表标题")
    p_trend.add_argument("--output", required=True, help="输出文件路径")

    p_bar = sub.add_parser("bar", help="生成柱状对比图")
    p_bar.add_argument("--data", required=True, help="JSON 数据（键值对）")
    p_bar.add_argument("--title", default="财务指标对比", help="图表标题")
    p_bar.add_argument("--output", required=True, help="输出文件路径")

    p_radar = sub.add_parser("radar", help="生成雷达图")
    p_radar.add_argument("--data", required=True, help="JSON 数据（维度:评分）")
    p_radar.add_argument("--title", default="财务健康度综合评价", help="图表标题")
    p_radar.add_argument("--output", required=True, help="输出文件路径")

    args = parser.parse_args()

    if args.command == "trend":
        from pathlib import Path
        raw = json.loads(Path(args.data).read_text(encoding="utf-8"))
        periods = raw.get("periods", [])
        indicators = {k: v for k, v in raw.items() if k != "periods"}
        path = generate_trend_chart(indicators, periods, args.title, args.output)
        print(f"趋势图已保存: {path}")

    elif args.command == "bar":
        data = json.loads(args.data)
        path = generate_bar_comparison(data, args.title, args.output)
        print(f"柱状图已保存: {path}")

    elif args.command == "radar":
        data = json.loads(args.data)
        path = generate_radar_chart(data, args.title, args.output)
        print(f"雷达图已保存: {path}")

    else:
        parser.print_help()
        sys.exit(1)


if __name__ == "__main__":
    main()
