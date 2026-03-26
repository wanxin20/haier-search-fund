"""Built-in tools exposed via SDK MCP server."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from claude_agent_sdk import tool, create_sdk_mcp_server

from ..config import get_settings
from ..utils.logger import get_logger

logger = get_logger(__name__)


@tool(
    "search_knowledge",
    "在本地知识库中进行语义搜索，返回最相关的文档片段。用于查找项目研究资料、行业报告、尽调文档等。",
    {
        "type": "object",
        "properties": {
            "query": {"type": "string", "description": "搜索查询文本"},
            "top_k": {"type": "integer", "description": "返回结果数量", "default": 5},
        },
        "required": ["query"],
    },
)
async def search_knowledge(args: dict[str, Any]) -> dict[str, Any]:
    """Search the local knowledge base (RAG) for relevant documents."""
    from ..rag.retriever import Retriever

    settings = get_settings()
    retriever = Retriever(settings)
    query = args["query"]
    top_k = args.get("top_k", 5)
    results = await asyncio.to_thread(retriever.search, query, top_k=top_k)

    if not results:
        return {"content": [{"type": "text", "text": "未找到相关知识条目。"}]}

    parts: list[str] = []
    for i, hit in enumerate(results, 1):
        source = hit.get("source", "unknown")
        text = hit.get("text", "")
        score = hit.get("score", 0.0)
        parts.append(f"[{i}] (score={score:.3f}, source={source})\n{text}")

    return {"content": [{"type": "text", "text": "\n\n".join(parts)}]}


@tool(
    "generate_chart",
    "生成 Echarts 图表配置 JSON，前端 EchartsView 组件自动渲染为可视化图表。支持 bar/line/pie/radar 类型。",
    {
        "type": "object",
        "properties": {
            "chart_type": {"type": "string", "description": "图表类型: bar, line, pie, radar"},
            "title": {"type": "string", "description": "图表标题"},
            "labels": {"type": "array", "items": {"type": "string"}, "description": "标签列表（X轴/分类）"},
            "datasets": {
                "type": "array",
                "items": {"type": "object"},
                "description": "数据集数组，每项含 name(str) 和 data(number[])",
            },
        },
        "required": ["chart_type", "title", "labels", "datasets"],
    },
)
async def generate_chart(args: dict[str, Any]) -> dict[str, Any]:
    """Generate an Echarts option JSON for the frontend EchartsView component."""
    chart_type = args["chart_type"]
    option: dict[str, Any] = {
        "title": {"text": args["title"]},
        "tooltip": {},
        "legend": {"data": [ds["name"] for ds in args["datasets"]]},
        "series": [
            {"name": ds["name"], "type": chart_type, "data": ds["data"]}
            for ds in args["datasets"]
        ],
    }
    if chart_type != "pie":
        option["xAxis"] = {"data": args["labels"]}
        option["yAxis"] = {}
    # Wrap in _artifact envelope so frontend routes to EchartsView
    result = {"_artifact": "echarts", "option": option}
    return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}]}


@tool(
    "generate_diagram",
    "生成 Mermaid 图表。支持 flowchart, sequenceDiagram, classDiagram, stateDiagram, erDiagram, gantt, pie, mindmap 类型。",
    {
        "type": "object",
        "properties": {
            "diagram_type": {
                "type": "string",
                "description": "图表类型: flowchart, sequenceDiagram, classDiagram, stateDiagram, erDiagram, gantt, pie, mindmap",
            },
            "definition": {"type": "string", "description": "Mermaid DSL 定义内容"},
            "title": {"type": "string", "description": "图表标题（可选）", "default": ""},
        },
        "required": ["diagram_type", "definition"],
    },
)
async def generate_diagram(args: dict[str, Any]) -> dict[str, Any]:
    """Generate a Mermaid diagram artifact for the frontend MermaidView component."""
    diagram_type = args["diagram_type"]
    definition = args["definition"]
    title = args.get("title", "")
    result = {
        "_artifact": "mermaid",
        "definition": definition,
        "title": title,
        "diagram_type": diagram_type,
    }
    return {"content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}]}


def _make_skill_tool(manifest: dict[str, Any], executor):
    """Dynamically create an @tool from a skill manifest for MCP registration."""
    name = manifest["name"]
    desc = manifest.get("description", "")
    schema = manifest.get("input_schema", {"type": "object", "properties": {}})

    @tool(name, desc, schema)
    async def skill_handler(args: dict[str, Any]) -> dict[str, Any]:
        result = await executor.execute(name, args)
        return {"content": [{"type": "text", "text": str(result)}]}

    return skill_handler


def build_haier_mcp_server(skill_registry=None):
    """Create the MCP server with Haier tools + installed skill tools."""
    all_tools = [search_knowledge, generate_chart, generate_diagram]

    # Dynamically register installed skills as MCP tools
    if skill_registry is not None:
        from ..skills.executor import SkillExecutor

        skill_registry.scan()
        executor = SkillExecutor(skill_registry.skills_dir)
        for manifest in skill_registry.all():
            if manifest.get("enabled", True):
                all_tools.append(_make_skill_tool(manifest, executor))

    return create_sdk_mcp_server(
        name="haier-tools",
        version="1.0.0",
        tools=all_tools,
    )
