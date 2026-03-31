#!/usr/bin/env python3
"""图表生成脚本 — 根据财务数据生成可视化图表。"""

import sys
import json
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def generate_bar_chart(data: dict, output_path: str) -> str:
    """生成柱状图并保存为 PNG。"""
    labels = list(data.keys())
    values = list(data.values())

    plt.figure(figsize=(10, 6))
    plt.bar(labels, values, color="#2563eb")
    plt.title("财务指标对比")
    plt.tight_layout()
    plt.savefig(output_path, dpi=150)
    plt.close()
    return output_path


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("用法: python chart_generator.py <json_data> <output.png>", file=sys.stderr)
        sys.exit(1)
    data = json.loads(sys.argv[1])
    path = generate_bar_chart(data, sys.argv[2])
    print(f"图表已保存: {path}")
