"""产业图谱构建工具 — 支持图谱创建、导入、校验与序列化。

提供三个核心命令：
- build: 根据行业名称创建标准化图谱 JSON 骨架
- import: 从 CSV/JSON 文件导入已有图谱数据
- validate: 校验图谱结构完整性与数据合理性
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any


# ── 图谱构建 ──────────────────────────────────────────────────

def _make_graph_skeleton(
    industry: str,
    node_count: dict[str, int] | None = None,
) -> dict[str, Any]:
    """创建标准化图谱 JSON 骨架结构（公共复用）。"""
    return {
        "meta": {
            "industry": industry,
            "created_at": "",  # 由调用方填充
            "author": "AI 分析师",
            "version": "1.0",
            "node_count": node_count or {"l1": 0, "l2": 0, "l3": 0},
        },
        "nodes": [],
        "edges": [],
    }


def build_graph(industry: str) -> dict[str, Any]:
    """根据行业名称创建空白图谱骨架。返回标准化图谱 JSON 结构。"""
    graph = _make_graph_skeleton(industry, node_count={"l1": 1, "l2": 0, "l3": 0})
    graph["nodes"].append({
        "id": _make_id(industry),
        "name": industry,
        "level": 1,
        "parent_id": None,
        "description": f"{industry}产业",
    })
    return graph


def add_node(
    graph: dict[str, Any],
    node_id: str,
    name: str,
    level: int,
    parent_id: str,
    description: str = "",
    market_size: float | None = None,
    growth_rate: float | None = None,
    tech_maturity: int | None = None,
    import_dependency: float | None = None,
    key_players: list[str] | None = None,
) -> dict[str, Any]:
    """向图谱中添加节点并自动创建边关系。返回新增的节点字典。"""
    node: dict[str, Any] = {
        "id": node_id,
        "name": name,
        "level": level,
        "parent_id": parent_id,
        "description": description,
    }
    # 仅写入非 None 的可选属性
    for attr_name, attr_val in [
        ("market_size", market_size),
        ("growth_rate", growth_rate),
        ("tech_maturity", tech_maturity),
        ("import_dependency", import_dependency),
        ("key_players", key_players),
    ]:
        if attr_val is not None:
            node[attr_name] = attr_val
    graph["nodes"].append(node)
    graph["edges"].append({
        "source": parent_id,
        "target": node_id,
        "relation": "contains",
    })

    # 更新节点计数
    level_key = f"l{level}"
    if level_key in graph["meta"]["node_count"]:
        graph["meta"]["node_count"][level_key] += 1

    return node


# ── 数据导入 ──────────────────────────────────────────────────

def import_from_csv(file_path: str) -> dict[str, Any]:
    """从 CSV 文件导入图谱数据。

    CSV 格式要求：id, name, level, parent_id, description, [可选属性列...]
    返回标准化图谱 JSON 结构。
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"文件不存在: {file_path}")

    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []

    with open(path, encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            node: dict[str, Any] = {
                "id": row["id"],
                "name": row["name"],
                "level": int(row["level"]),
                "parent_id": row.get("parent_id") or None,
                "description": row.get("description", ""),
            }

            # 导入可选数值属性
            for key in ("market_size", "growth_rate", "import_dependency", "cr5"):
                if key in row and row[key]:
                    node[key] = float(row[key])

            for key in ("tech_maturity", "funding_heat", "policy_support"):
                if key in row and row[key]:
                    node[key] = int(row[key])

            if "key_players" in row and row["key_players"]:
                node["key_players"] = [
                    p.strip() for p in row["key_players"].split(";")
                ]

            nodes.append(node)

            if node["parent_id"]:
                edges.append({
                    "source": node["parent_id"],
                    "target": node["id"],
                    "relation": "contains",
                })

    # 单次遍历统计各层级数量
    level_counts = Counter(n["level"] for n in nodes)
    l1_nodes = [n for n in nodes if n["level"] == 1]
    industry = l1_nodes[0]["name"] if l1_nodes else "未知行业"

    graph: dict[str, Any] = _make_graph_skeleton(
        industry,
        node_count={"l1": level_counts[1], "l2": level_counts[2], "l3": level_counts[3]},
    )
    graph["nodes"] = nodes
    graph["edges"] = edges
    return graph


def import_from_json(file_path: str) -> dict[str, Any]:
    """从 JSON 文件导入图谱数据。文件应符合标准图谱 JSON 结构。"""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"文件不存在: {file_path}")

    with open(path, encoding="utf-8") as f:
        graph: dict[str, Any] = json.load(f)

    # 确保基本结构完整
    if "meta" not in graph:
        graph["meta"] = {}
    if "nodes" not in graph:
        graph["nodes"] = []
    if "edges" not in graph:
        graph["edges"] = []

    return graph


# ── 图谱校验 ──────────────────────────────────────────────────

def validate_graph(graph: dict[str, Any]) -> list[str]:
    """校验图谱结构完整性与数据合理性。返回错误列表，空列表表示校验通过。"""
    errors: list[str] = []
    nodes = graph.get("nodes", [])
    node_ids = {n["id"] for n in nodes}

    # 1. ID 唯一性
    seen_ids: set[str] = set()
    for node in nodes:
        nid = node["id"]
        if nid in seen_ids:
            errors.append(f"ID 重复: {nid}")
        seen_ids.add(nid)

    # 2. 父子关系有效性
    for node in nodes:
        pid = node.get("parent_id")
        if pid is not None and pid not in node_ids:
            errors.append(
                f"节点 {node['id']} 的 parent_id '{pid}' 不存在"
            )

    # 3. 层级完整性：每个 L2 至少有 2 个 L3 子节点
    # 单次遍历按 parent_id 分组 L3 子节点，避免 O(n²)
    l3_children_by_parent: dict[str, int] = Counter(
        n.get("parent_id", "")
        for n in nodes
        if n.get("level") == 3
    )
    for node in nodes:
        if node.get("level") == 2:
            child_count = l3_children_by_parent.get(node["id"], 0)
            if child_count < 2:
                errors.append(
                    f"L2 节点 '{node['name']}' ({node['id']}) 仅有 {child_count} 个 L3 子节点，最少需要 2 个"
                )

    # 4. 数据合理性
    for node in nodes:
        ms = node.get("market_size")
        if ms is not None and ms <= 0:
            errors.append(f"节点 '{node['name']}' 的 market_size ({ms}) 应 > 0")

        gr = node.get("growth_rate")
        if gr is not None and not (-0.5 <= gr <= 5.0):
            errors.append(
                f"节点 '{node['name']}' 的 growth_rate ({gr}) 应在 [-0.5, 5.0] 区间内"
            )

        tm = node.get("tech_maturity")
        if tm is not None and not (1 <= tm <= 5):
            errors.append(
                f"节点 '{node['name']}' 的 tech_maturity ({tm}) 应在 1-5 之间"
            )

    # 5. L3 必填属性覆盖率
    l3_nodes = [n for n in nodes if n.get("level") == 3]
    if l3_nodes:
        required_optional = ["market_size", "growth_rate", "tech_maturity"]
        filled = sum(
            1 for n in l3_nodes
            for attr in required_optional
            if n.get(attr) is not None
        )
        total = len(l3_nodes) * len(required_optional)
        coverage = filled / total if total > 0 else 0
        if coverage < 0.8:
            errors.append(
                f"L3 节点属性覆盖率仅 {coverage:.0%}，建议 ≥ 80%"
            )

    return errors


# ── 辅助函数 ──────────────────────────────────────────────────

def _make_id(name: str) -> str:
    """将中文名称转为简短的哈希 ID，用于图谱节点标识。"""
    h = hashlib.md5(name.encode("utf-8")).hexdigest()[:6]
    return f"ind_{h}"


def save_graph(graph: dict[str, Any], output_path: str) -> str:
    """将图谱保存为 JSON 文件。返回保存路径。"""
    path = Path(output_path)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(graph, f, ensure_ascii=False, indent=2)
    return str(path)


# ── CLI 入口 ──────────────────────────────────────────────────

def main() -> None:
    """命令行入口。支持 build / import / validate 三个子命令。"""
    parser = argparse.ArgumentParser(description="产业图谱构建工具")
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # build 子命令
    build_parser = subparsers.add_parser("build", help="创建空白图谱骨架")
    build_parser.add_argument("--industry", required=True, help="行业名称")
    build_parser.add_argument("--output", required=True, help="输出文件路径")

    # import 子命令
    import_parser = subparsers.add_parser("import", help="从文件导入图谱")
    import_parser.add_argument("--file", required=True, help="输入文件路径 (CSV/JSON)")
    import_parser.add_argument("--output", required=True, help="输出文件路径")

    # validate 子命令
    validate_parser = subparsers.add_parser("validate", help="校验图谱完整性")
    validate_parser.add_argument("--file", required=True, help="图谱 JSON 文件路径")

    args = parser.parse_args()

    if args.command == "build":
        graph = build_graph(args.industry)
        save_graph(graph, args.output)
        count = graph["meta"]["node_count"]
        print(
            f"已创建 {args.industry} 图谱骨架: "
            f"L1={count['l1']}, L2={count['l2']}, L3={count['l3']}"
        )

    elif args.command == "import":
        file_path = args.file
        if file_path.endswith(".csv"):
            graph = import_from_csv(file_path)
        elif file_path.endswith(".json"):
            graph = import_from_json(file_path)
        else:
            print(f"不支持的文件格式: {file_path}（仅支持 .csv 和 .json）")
            sys.exit(1)

        # 导入后自动校验
        errors = validate_graph(graph)
        save_graph(graph, args.output)
        count = graph["meta"]["node_count"]
        print(
            f"已导入图谱: {graph['meta'].get('industry', '未知')}, "
            f"L1={count['l1']}, L2={count['l2']}, L3={count['l3']}"
        )
        if errors:
            print(f"⚠️ 发现 {len(errors)} 个校验问题:")
            for e in errors:
                print(f"  - {e}")

    elif args.command == "validate":
        with open(args.file, encoding="utf-8") as f:
            graph = json.load(f)
        errors = validate_graph(graph)
        if errors:
            print(f"❌ 校验未通过，发现 {len(errors)} 个问题:")
            for e in errors:
                print(f"  - {e}")
            sys.exit(1)
        else:
            print("✅ 图谱校验通过")

    else:
        parser.print_help()


if __name__ == "__main__":
    main()
