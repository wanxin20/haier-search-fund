#!/usr/bin/env python3
"""图表生成脚本 — 根据产业分析数据生成可视化图表。"""

from __future__ import annotations

import sys
import json
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams["font.sans-serif"] = ["SimHei", "Microsoft YaHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

CHART_DPI = 150
Y_AXIS_HEADROOM = 1.15


def generate_radar_chart(data: dict[str, Any], output_path: str) -> str:
    """生成六维雷达图（产业健康评估）。

    Args:
        data: {"labels": [...], "values": [...]}
        output_path: 输出图片路径
    """
    import numpy as np

    labels = data["labels"]
    values = data["values"]
    n = len(labels)

    angles = np.linspace(0, 2 * np.pi, n, endpoint=False).tolist()
    values_plot = values + [values[0]]
    angles += [angles[0]]

    fig, ax = plt.subplots(figsize=(8, 8), subplot_kw=dict(polar=True))
    ax.plot(angles, values_plot, "o-", linewidth=2, color="#1890ff")
    ax.fill(angles, values_plot, alpha=0.25, color="#1890ff")
    ax.set_thetagrids(np.degrees(angles[:-1]), labels)
    ax.set_ylim(0, 100)
    ax.set_title("产业健康度雷达图", pad=20, fontsize=16)
    plt.tight_layout()
    plt.savefig(output_path, dpi=CHART_DPI, bbox_inches="tight")
    plt.close()
    return output_path


def generate_bar_chart(data: dict[str, Any], output_path: str) -> str:
    """生成柱状图（产业对比/排行）。

    Args:
        data: {"labels": [...], "values": [...], "title": "...", "ylabel": "..."}
        output_path: 输出图片路径
    """
    labels = data["labels"]
    values = data["values"]
    title = data.get("title", "产业指标对比")
    ylabel = data.get("ylabel", "分数")

    colors = []
    for v in values:
        if v >= 80:
            colors.append("#52c41a")
        elif v >= 65:
            colors.append("#1890ff")
        elif v >= 50:
            colors.append("#faad14")
        elif v >= 35:
            colors.append("#fa8c16")
        else:
            colors.append("#ff4d4f")

    fig, ax = plt.subplots(figsize=(12, 6))
    bars = ax.bar(labels, values, color=colors, edgecolor="white", linewidth=0.5)

    for bar, val in zip(bars, values):
        ax.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height() + 1,
            f"{val:.1f}",
            ha="center",
            va="bottom",
            fontsize=10,
        )

    ax.set_ylabel(ylabel)
    ax.set_title(title, fontsize=14)
    ax.set_ylim(0, max(values) * Y_AXIS_HEADROOM)
    plt.tight_layout()
    plt.savefig(output_path, dpi=CHART_DPI, bbox_inches="tight")
    plt.close()
    return output_path


def generate_heatmap(data: dict[str, Any], output_path: str) -> str:
    """生成热力图。

    Args:
        data: {"rows": [{"name": ...}], "columns": [...], "values": [[...]], "metric_label": "..."}
        output_path: 输出图片路径
    """
    import numpy as np

    row_labels = [r["name"] for r in data["rows"]]
    col_labels = data["columns"]
    values = np.array(data["values"])
    metric_label = data.get("metric_label", "数值")

    fig, ax = plt.subplots(figsize=(max(8, len(col_labels) * 1.5), max(4, len(row_labels) * 0.8)))
    im = ax.imshow(values, cmap="YlOrRd", aspect="auto")

    ax.set_xticks(range(len(col_labels)))
    ax.set_xticklabels(col_labels, rotation=45, ha="right")
    ax.set_yticks(range(len(row_labels)))
    ax.set_yticklabels(row_labels)

    # 在单元格中显示数值
    for i in range(len(row_labels)):
        for j in range(len(col_labels)):
            ax.text(j, i, f"{values[i, j]:.0f}", ha="center", va="center", fontsize=9)

    plt.colorbar(im, label=metric_label)
    ax.set_title(f"产业{metric_label}热力图", fontsize=14)
    plt.tight_layout()
    plt.savefig(output_path, dpi=CHART_DPI, bbox_inches="tight")
    plt.close()
    return output_path


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print(
            "用法:\n"
            "  python chart_bundler.py radar <data.json> <output.png>\n"
            "  python chart_bundler.py bar <data.json> <output.png>\n"
            "  python chart_bundler.py heatmap <data.json> <output.png>",
            file=sys.stderr,
        )
        sys.exit(1)

    chart_type = sys.argv[1]
    with open(sys.argv[2], encoding="utf-8") as f:
        chart_data = json.load(f)
    output = sys.argv[3]

    if chart_type == "radar":
        path = generate_radar_chart(chart_data, output)
    elif chart_type == "bar":
        path = generate_bar_chart(chart_data, output)
    elif chart_type == "heatmap":
        path = generate_heatmap(chart_data, output)
    else:
        print(f"未知图表类型: {chart_type}", file=sys.stderr)
        sys.exit(1)

    print(f"图表已保存: {path}")
