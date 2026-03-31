"""产业图谱可视化工具 — 支持树状图、热力图生成。

使用方式：
    # 生成树状图
    python heatmap_generator.py tree --data graph.json --output tree.png

    # 生成热力图
    python heatmap_generator.py heatmap --data graph.json --metric market_size --output heatmap.png
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")  # 必须在 pyplot 导入前设置，否则后端可能不生效
import matplotlib.pyplot as plt
import numpy as np

# ── 指标名称映射 ──────────────────────────────────────────────

METRIC_NAMES: dict[str, str] = {
    "market_size": "市场规模（亿元）",
    "growth_rate": "近3年 CAGR",
    "tech_maturity": "技术成熟度",
    "import_dependency": "进口依赖度",
    "cr5": "CR5 集中度",
    "funding_heat": "融资热度",
}


# ── 样式配置加载 ──────────────────────────────────────────────

# 默认配置（当 graph-config.json 不可用时使用）
DEFAULT_CONFIG: dict[str, Any] = {
    "graph_style": {
        "color_scheme": {
            "l1_color": "#1a365d",
            "l2_color": "#2563eb",
            "l3_color": "#60a5fa",
            "edge_color": "#94a3b8",
            "highlight_color": "#dc2626",
        },
        "font": {
            "family": "SimHei",
            "title_size": 16,
            "label_size": 11,
        },
        "figure": {
            "tree_size": [16, 12],
            "heatmap_size": [14, 10],
            "dpi": 150,
        },
    },
    "heatmap": {
        "cmap": "YlOrRd",
        "annotation_format": ".1f",
        "linewidths": 0.5,
        "linecolor": "white",
    },
    "tree": {
        "node_size_l1": 3000,
        "node_size_l2": 2000,
        "node_size_l3": 1200,
        "edge_width": 1.5,
    },
}


def load_config(config_path: str | None = None) -> dict[str, Any]:
    """加载可视化样式配置。优先从指定路径读取，否则使用默认配置。"""
    if config_path and Path(config_path).exists():
        with open(config_path, encoding="utf-8") as f:
            return json.load(f)
    return DEFAULT_CONFIG


# ── 树状图生成 ──────────────────────────────────────────────────

def generate_tree(
    graph_data: dict[str, Any],
    output_path: str,
    config: dict[str, Any] | None = None,
) -> str:
    """生成产业图谱树状图。

    使用 matplotlib 手动布局实现层级树状图，不依赖 networkx 布局算法。
    返回图片保存路径。
    """
    if config is None:
        config = DEFAULT_CONFIG

    style = config.get("graph_style", {})
    colors = style.get("color_scheme", {})
    font_cfg = style.get("font", {})
    fig_cfg = style.get("figure", {})
    tree_cfg = config.get("tree", {})

    if not graph_data.get("nodes"):
        print("图谱中无节点数据")
        return output_path

    # 使用 rc_context 避免全局 rcParams 污染
    fig_size = fig_cfg.get("tree_size", [16, 12])
    dpi = fig_cfg.get("dpi", 150)
    rc_overrides = {
        "font.sans-serif": [font_cfg.get("family", "SimHei")],
        "axes.unicode_minus": False,
    }
    with matplotlib.rc_context(rc_overrides):
        return _render_tree(graph_data, output_path, fig_size, dpi, colors, font_cfg, tree_cfg)


def _render_tree(
    graph_data: dict[str, Any],
    output_path: str,
    fig_size: list[int],
    dpi: int,
    colors: dict[str, Any],
    font_cfg: dict[str, Any],
    tree_cfg: dict[str, Any],
) -> str:
    """树状图渲染实现（在 rc_context 内调用）。"""
    nodes = graph_data.get("nodes", [])
    fig, ax = plt.subplots(figsize=fig_size, dpi=dpi)

    # 按层级分组
    nodes_by_level: dict[int, list[dict[str, Any]]] = {}
    for n in nodes:
        lv = n.get("level", 0)
        nodes_by_level.setdefault(lv, []).append(n)

    l1_nodes = nodes_by_level.get(1, [])
    l2_nodes = nodes_by_level.get(2, [])
    l3_nodes = nodes_by_level.get(3, [])

    # 计算布局位置
    positions: dict[str, tuple[float, float]] = {}
    for node in l1_nodes:
        positions[node["id"]] = (0.5, 0.9)

    if l2_nodes:
        spacing = 1.0 / (len(l2_nodes) + 1)
        for i, node in enumerate(l2_nodes):
            positions[node["id"]] = ((i + 1) * spacing, 0.55)

    if l3_nodes:
        l3_by_parent: dict[str, list[dict[str, Any]]] = {}
        for node in l3_nodes:
            pid = node.get("parent_id", "")
            l3_by_parent.setdefault(pid, []).append(node)

        for pid, children in l3_by_parent.items():
            if pid in positions:
                parent_x = positions[pid][0]
                child_width = min(0.15, 0.8 / max(len(l3_nodes), 1))
                start_x = parent_x - child_width * (len(children) - 1) / 2
                for j, child in enumerate(children):
                    positions[child["id"]] = (start_x + j * child_width, 0.15)

    # 绘制边
    edge_color = colors.get("edge_color", "#94a3b8")
    edge_width = tree_cfg.get("edge_width", 1.5)
    for edge in graph_data.get("edges", []):
        src = edge.get("source", "")
        tgt = edge.get("target", "")
        if src in positions and tgt in positions:
            x_vals = [positions[src][0], positions[tgt][0]]
            y_vals = [positions[src][1], positions[tgt][1]]
            ax.plot(x_vals, y_vals, color=edge_color, linewidth=edge_width, zorder=1)

    # 绘制节点
    level_colors = {
        1: colors.get("l1_color", "#1a365d"),
        2: colors.get("l2_color", "#2563eb"),
        3: colors.get("l3_color", "#60a5fa"),
    }
    level_sizes = {
        1: tree_cfg.get("node_size_l1", 3000),
        2: tree_cfg.get("node_size_l2", 2000),
        3: tree_cfg.get("node_size_l3", 1200),
    }

    for node in nodes:
        nid = node["id"]
        if nid not in positions:
            continue
        x, y = positions[nid]
        level = node.get("level", 1)
        color = level_colors.get(level, "#60a5fa")
        size = level_sizes.get(level, 1200)

        ax.scatter(x, y, s=size, c=color, zorder=2, edgecolors="white", linewidths=1.5)
        ax.annotate(
            node.get("name", nid),
            (x, y),
            textcoords="offset points",
            xytext=(0, -20 if level == 3 else 15),
            ha="center",
            fontsize=font_cfg.get("label_size", 11),
            fontweight="bold" if level <= 2 else "normal",
        )

    # 标题
    industry = graph_data.get("meta", {}).get("industry", "产业")
    ax.set_title(
        f"{industry} 产业图谱",
        fontsize=font_cfg.get("title_size", 16),
        fontweight="bold",
        pad=20,
    )

    ax.set_xlim(-0.05, 1.05)
    ax.set_ylim(0, 1)
    ax.axis("off")
    plt.tight_layout()
    plt.savefig(output_path, bbox_inches="tight")
    plt.close()

    print(f"✅ 树状图已生成: {output_path}")
    return output_path


# ── 热力图生成 ──────────────────────────────────────────────────

def generate_heatmap(
    graph_data: dict[str, Any],
    metric: str,
    output_path: str,
    config: dict[str, Any] | None = None,
) -> str:
    """生成产业环节指标热力图。

    按 L2 分组，展示 L3 节点在指定指标上的热力分布。
    返回图片保存路径。
    """
    if config is None:
        config = DEFAULT_CONFIG

    style = config.get("graph_style", {})
    font_cfg = style.get("font", {})
    fig_cfg = style.get("figure", {})
    heatmap_cfg = config.get("heatmap", {})

    nodes = graph_data.get("nodes", [])

    # 单次遍历按层级分组
    l2_nodes: list[dict[str, Any]] = []
    l3_nodes: list[dict[str, Any]] = []
    for n in nodes:
        lv = n.get("level")
        if lv == 2:
            l2_nodes.append(n)
        elif lv == 3:
            l3_nodes.append(n)

    if not l3_nodes:
        print("无 L3 节点数据，无法生成热力图")
        return output_path

    # 按 L2 分组 L3 节点
    l2_map = {n["id"]: n["name"] for n in l2_nodes}
    groups: dict[str, list[dict[str, Any]]] = {}
    for node in l3_nodes:
        pid = node.get("parent_id", "其他")
        label = l2_map.get(pid, pid)
        groups.setdefault(label, []).append(node)

    # 构建矩阵数据 + 每个单元格的独立标签
    group_names = list(groups.keys())
    max_cols = max(len(v) for v in groups.values())

    matrix = np.full((len(group_names), max_cols), np.nan)
    cell_labels = np.full((len(group_names), max_cols), "", dtype=object)

    for i, (group, items) in enumerate(groups.items()):
        for j, item in enumerate(items):
            val = item.get(metric)
            if val is not None:
                matrix[i, j] = float(val)
            cell_labels[i, j] = item.get("name", "")

    # 使用 rc_context 避免全局 rcParams 污染
    rc_overrides = {
        "font.sans-serif": [font_cfg.get("family", "SimHei")],
        "axes.unicode_minus": False,
    }
    with matplotlib.rc_context(rc_overrides):
        fig_size = fig_cfg.get("heatmap_size", [14, 10])
        dpi = fig_cfg.get("dpi", 150)
        fig, ax = plt.subplots(figsize=fig_size, dpi=dpi)

        cmap = heatmap_cfg.get("cmap", "YlOrRd")
        im = ax.imshow(matrix, cmap=cmap, aspect="auto")

        # 标注数值 + 节点名称
        ann_fmt = heatmap_cfg.get("annotation_format", ".1f")
        ann_fontsize = font_cfg.get("annotation_size", 9)
        for i in range(matrix.shape[0]):
            for j in range(matrix.shape[1]):
                val = matrix[i, j]
                label = cell_labels[i, j]
                if not np.isnan(val):
                    ax.text(
                        j, i, f"{label}\n{val:{ann_fmt}}",
                        ha="center", va="center",
                        fontsize=ann_fontsize, color="black",
                    )

        # Y 轴：L2 分组名称
        ax.set_yticks(range(len(group_names)))
        ax.set_yticklabels(group_names, fontsize=font_cfg.get("label_size", 11))

        # X 轴：使用列序号（各行内容不同，不适合共用标签）
        ax.set_xticks(range(max_cols))
        ax.set_xticklabels(
            [f"#{j + 1}" for j in range(max_cols)],
            fontsize=ann_fontsize,
        )

        # 指标名称映射
        metric_label = METRIC_NAMES.get(metric, metric)

        industry = graph_data.get("meta", {}).get("industry", "产业")
        ax.set_title(
            f"{industry} — {metric_label} 热力图",
            fontsize=font_cfg.get("title_size", 16),
            fontweight="bold",
            pad=15,
        )

        plt.colorbar(im, ax=ax, label=metric_label, shrink=0.8)
        plt.tight_layout()
        plt.savefig(output_path, bbox_inches="tight")
        plt.close()

    print(f"✅ 热力图已生成: {output_path}")
    return output_path


# ── CLI 入口 ──────────────────────────────────────────────────

def main() -> None:
    """命令行入口。支持 tree / heatmap 两个子命令。"""
    parser = argparse.ArgumentParser(description="产业图谱可视化工具")
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # tree 子命令
    tree_parser = subparsers.add_parser("tree", help="生成树状图")
    tree_parser.add_argument("--data", required=True, help="图谱 JSON 文件路径")
    tree_parser.add_argument("--output", required=True, help="输出图片路径")
    tree_parser.add_argument("--config", help="样式配置文件路径（可选）")

    # heatmap 子命令
    heatmap_parser = subparsers.add_parser("heatmap", help="生成热力图")
    heatmap_parser.add_argument("--data", required=True, help="图谱 JSON 文件路径")
    heatmap_parser.add_argument(
        "--metric", required=True,
        help="指标名称 (market_size/growth_rate/tech_maturity/import_dependency/cr5/funding_heat)",
    )
    heatmap_parser.add_argument("--output", required=True, help="输出图片路径")
    heatmap_parser.add_argument("--config", help="样式配置文件路径（可选）")

    args = parser.parse_args()

    if args.command in ("tree", "heatmap"):
        data_path = Path(args.data)
        if not data_path.exists():
            print(f"文件不存在: {args.data}")
            sys.exit(1)

        with open(data_path, encoding="utf-8") as f:
            graph_data = json.load(f)

        config = load_config(getattr(args, "config", None))

        if args.command == "tree":
            generate_tree(graph_data, args.output, config)
        else:
            generate_heatmap(graph_data, args.metric, args.output, config)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
