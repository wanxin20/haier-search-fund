"""Built-in tools exposed to the Claude agent as function_tool definitions."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Callable

from ..config import get_settings
from ..utils.logger import get_logger

logger = get_logger(__name__)

# Map of tool_name → callable handler
TOOL_HANDLERS: dict[str, Callable[..., Any]] = {}


def _register(name: str):
    """Decorator that registers a function as a tool handler."""
    def decorator(fn: Callable):
        TOOL_HANDLERS[name] = fn
        return fn
    return decorator


# ------------------------------------------------------------------
# Tool: search_knowledge
# ------------------------------------------------------------------

@_register("search_knowledge")
def search_knowledge(query: str, top_k: int = 5) -> str:
    """Search the local knowledge base (RAG) for relevant documents."""
    from ..rag.retriever import Retriever

    settings = get_settings()
    retriever = Retriever(settings)
    results = retriever.search(query, top_k=top_k)
    if not results:
        return "未找到相关知识条目。"
    parts: list[str] = []
    for i, hit in enumerate(results, 1):
        source = hit.get("source", "unknown")
        text = hit.get("text", "")
        score = hit.get("score", 0.0)
        parts.append(f"[{i}] (score={score:.3f}, source={source})\n{text}")
    return "\n\n".join(parts)


# ------------------------------------------------------------------
# Tool: read_local_file
# ------------------------------------------------------------------

@_register("read_local_file")
def read_local_file(file_path: str, max_chars: int = 50_000) -> str:
    """Read a local file and return its text content (UTF-8)."""
    settings = get_settings()
    data_dir = Path(settings.db_path).parent / "data"
    target = (data_dir / file_path).resolve()
    # Security: must stay under data_dir
    if not str(target).startswith(str(data_dir.resolve())):
        return "错误: 路径越界，无法读取该文件。"
    if not target.is_file():
        return f"错误: 文件不存在 — {file_path}"
    try:
        text = target.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return "错误: 无法以 UTF-8 读取该文件（可能是二进制文件）。"
    if len(text) > max_chars:
        text = text[:max_chars] + f"\n...(已截断, 原始长度 {len(text)} 字符)"
    return text


# ------------------------------------------------------------------
# Tool: generate_chart
# ------------------------------------------------------------------

@_register("generate_chart")
def generate_chart(
    chart_type: str,
    title: str,
    data: list[dict[str, Any]],
    x_field: str = "x",
    y_field: str = "y",
) -> str:
    """Generate a Vega-Lite JSON spec for visualisation in the frontend."""
    spec = {
        "$schema": "https://vega.github.io/schema/vega-lite/v5.json",
        "title": title,
        "width": 500,
        "height": 300,
        "data": {"values": data},
        "mark": chart_type,
        "encoding": {
            "x": {"field": x_field, "type": "nominal"},
            "y": {"field": y_field, "type": "quantitative"},
        },
    }
    return json.dumps(spec, ensure_ascii=False)


# ------------------------------------------------------------------
# Tool: analyze_data
# ------------------------------------------------------------------

@_register("analyze_data")
def analyze_data(description: str, data: list[dict[str, Any]]) -> str:
    """Perform basic descriptive statistics on tabular data."""
    if not data:
        return "没有数据可供分析。"

    # Collect numeric columns
    numeric_cols: dict[str, list[float]] = {}
    for row in data:
        for k, v in row.items():
            if isinstance(v, (int, float)):
                numeric_cols.setdefault(k, []).append(float(v))

    if not numeric_cols:
        return f"数据包含 {len(data)} 行，但未发现数值型列。"

    lines = [f"数据概览 ({len(data)} 行):"]
    for col, vals in numeric_cols.items():
        n = len(vals)
        s = sum(vals)
        mean = s / n
        sorted_vals = sorted(vals)
        median = (
            sorted_vals[n // 2]
            if n % 2
            else (sorted_vals[n // 2 - 1] + sorted_vals[n // 2]) / 2
        )
        lines.append(
            f"  {col}: min={min(vals):.2f}, max={max(vals):.2f}, "
            f"mean={mean:.2f}, median={median:.2f}, count={n}"
        )
    return "\n".join(lines)


# ------------------------------------------------------------------
# build_tools() — returns Anthropic tool definitions for messages.create()
# ------------------------------------------------------------------

def build_tools() -> list[dict]:
    """Return a list of tool definitions in Anthropic API format."""
    return [
        {
            "name": "search_knowledge",
            "description": "在本地知识库中进行语义搜索，返回最相关的文档片段。",
            "input_schema": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "搜索查询文本",
                    },
                    "top_k": {
                        "type": "integer",
                        "description": "返回结果数量",
                        "default": 5,
                    },
                },
                "required": ["query"],
            },
        },
        {
            "name": "read_local_file",
            "description": "读取本地数据目录下的文件内容（UTF-8 文本）。",
            "input_schema": {
                "type": "object",
                "properties": {
                    "file_path": {
                        "type": "string",
                        "description": "相对于数据目录的文件路径",
                    },
                    "max_chars": {
                        "type": "integer",
                        "description": "最大返回字符数",
                        "default": 50000,
                    },
                },
                "required": ["file_path"],
            },
        },
        {
            "name": "generate_chart",
            "description": "根据数据生成一个 Vega-Lite 图表规范（JSON），前端可直接渲染。",
            "input_schema": {
                "type": "object",
                "properties": {
                    "chart_type": {
                        "type": "string",
                        "description": "图表类型: bar, line, point, area 等",
                    },
                    "title": {"type": "string", "description": "图表标题"},
                    "data": {
                        "type": "array",
                        "items": {"type": "object"},
                        "description": "数据数组",
                    },
                    "x_field": {
                        "type": "string",
                        "description": "X 轴字段名",
                        "default": "x",
                    },
                    "y_field": {
                        "type": "string",
                        "description": "Y 轴字段名",
                        "default": "y",
                    },
                },
                "required": ["chart_type", "title", "data"],
            },
        },
        {
            "name": "analyze_data",
            "description": "对表格数据执行基本描述性统计分析。",
            "input_schema": {
                "type": "object",
                "properties": {
                    "description": {
                        "type": "string",
                        "description": "分析目标的简要描述",
                    },
                    "data": {
                        "type": "array",
                        "items": {"type": "object"},
                        "description": "待分析的数据（JSON 数组）",
                    },
                },
                "required": ["description", "data"],
            },
        },
    ]
