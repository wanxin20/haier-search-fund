"""SDK MCP 进程内工具 — 占位模块。

后续按需通过 @tool + create_sdk_mcp_server 注册 Python 原生业务工具，
如项目数据库查询、文件索引、记忆检索等。

当前为空壳，返回 None 表示不注册任何 MCP 服务器。
"""

from __future__ import annotations

from typing import Any


def build_mcp_servers() -> dict[str, Any] | None:
    """构建进程内 MCP 工具服务器，传入 ClaudeAgentOptions.mcp_servers。

    返回 None 表示不注册，SDK 忽略此参数。
    后续添加工具时示例：

        from claude_agent_sdk import create_sdk_mcp_server, tool

        @tool(name="search_knowledge", description="...", input_schema={...})
        async def search_knowledge(params):
            ...
            return {"content": [{"type": "text", "text": result}]}

        return {"haier": create_sdk_mcp_server("haier", tools=[search_knowledge])}
    """
    return None
