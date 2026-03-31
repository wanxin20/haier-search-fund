#!/usr/bin/env python3
"""可视化数据转换脚本 — 将原始产业数据转换为图表配置 JSON。"""

from __future__ import annotations

import sys
import json
from typing import Any


def build_tree_config(graph_data: dict[str, Any], options: dict[str, Any] | None = None) -> dict[str, Any]:
    """将产业图谱数据转换为树状图配置。

    Args:
        graph_data: 产业图谱 JSON（由 parse_industry_data.py 生成）
        options: 可选配置参数
    """
    opts = options or {}
    return {
        "chart_type": "tree",
        "layout": opts.get("layout", "top-to-bottom"),
        "node_size_field": opts.get("node_size_field", "market_size"),
        "node_color_field": opts.get("node_color_field", "health_score"),
        "color_range": opts.get("color_range", ["#ff4d4f", "#faad14", "#52c41a"]),
        "max_depth": opts.get("max_depth", 3),
        "default_expand_level": opts.get("default_expand_level", 2),
        "show_labels": True,
        "label_fields": ["name", "market_size"],
        "data": graph_data.get("levels", []),
    }


def build_chain_config(chain_data: dict[str, Any]) -> dict[str, Any]:
    """将产业链数据转换为链条图配置。

    Args:
        chain_data: 包含 stages 和 flows 的产业链数据
    """
    return {
        "chart_type": "chain",
        "chain_name": chain_data.get("chain_name", ""),
        "stages": chain_data.get("stages", []),
        "flows": chain_data.get("flows", []),
    }


def build_heatmap_config(
    rows: list[dict],
    columns: list[str],
    values: list[list[float]],
    metric: str = "deal_count",
    metric_label: str = "融资笔数",
) -> dict[str, Any]:
    """构建热力图配置。

    Args:
        rows: 行标签（产业列表），格式 [{"code": "NE.01", "name": "光伏"}, ...]
        columns: 列标签（时间维度），如 ["2024Q1", "2024Q2", ...]
        values: 二维数值矩阵
        metric: 度量指标标识
        metric_label: 度量指标展示名
    """
    return {
        "chart_type": "heatmap",
        "metric": metric,
        "metric_label": metric_label,
        "rows": rows,
        "columns": columns,
        "values": values,
    }


def build_geomap_config(layers: list[dict[str, Any]], map_level: str = "china") -> dict[str, Any]:
    """构建地图配置。

    Args:
        layers: 图层列表（choropleth 和 bubble 类型）
        map_level: 地图级别（china / province）
    """
    return {
        "chart_type": "geo_map",
        "map_level": map_level,
        "province_code": None,
        "layers": layers,
    }


def build_dashboard(
    name: str,
    panels: list[dict],
    filters: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """构建组合仪表盘配置。

    Args:
        name: 仪表盘名称
        panels: 面板列表，每个包含 position, chart_type, title, config
        filters: 全局过滤条件
    """
    return {
        "dashboard_name": name,
        "layout": "2x2",
        "panels": panels,
        "filters": filters or {},
    }


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(
            "用法:\n"
            "  python visualization_data.py tree <graph.json> [options.json]\n"
            "  python visualization_data.py chain <chain.json>\n"
            "  python visualization_data.py heatmap <data.json>\n"
            "  python visualization_data.py geomap <layers.json>",
            file=sys.stderr,
        )
        sys.exit(1)

    chart_type = sys.argv[1]
    with open(sys.argv[2], encoding="utf-8") as f:
        data = json.load(f)

    if chart_type == "tree":
        options = {}
        if len(sys.argv) > 3:
            with open(sys.argv[3], encoding="utf-8") as f:
                options = json.load(f)
        result = build_tree_config(data, options)
    elif chart_type == "chain":
        result = build_chain_config(data)
    elif chart_type == "heatmap":
        result = build_heatmap_config(
            rows=data["rows"],
            columns=data["columns"],
            values=data["values"],
            metric=data.get("metric", "deal_count"),
            metric_label=data.get("metric_label", "融资笔数"),
        )
    elif chart_type == "geomap":
        result = build_geomap_config(data.get("layers", []), data.get("map_level", "china"))
    else:
        print(f"未知图表类型: {chart_type}", file=sys.stderr)
        sys.exit(1)

    print(json.dumps(result, ensure_ascii=False, indent=2))
