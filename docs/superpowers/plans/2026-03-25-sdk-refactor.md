# Claude Agent SDK 重构计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将 haier-agent 的手写 Agent Loop、工具注册、会话管理、短期记忆、中断机制全部替换为 `claude-agent-sdk` 的内置能力，删除冗余代码，保留业务特有模块不变。

**Architecture:** 用 `ClaudeSDKClient` 替代手写 agentic while-loop；用 `@tool` + `create_sdk_mcp_server()` 替代手写工具 schema + handler registry；用 SDK session 管理 + 薄 SQLite 映射层替代完整 SessionManager；用 SDK 自动 Compaction 替代手写 token 窗口。保留 rag/、memory/long_term、memory/vector_store、memory/sync、sync/、skills/sandbox.py（第三方技能沙箱）。

**Tech Stack:** `claude-agent-sdk>=0.1.50`, `fastapi`, `sse-starlette`, `chromadb`, `sqlite3`

---

## 文件变更总览

| 操作 | 文件 | 职责 |
|------|------|------|
| **重写** | `engine/agent.py` | ClaudeSDKClient 驱动的 Agent，替代手写 while-loop |
| **重写** | `engine/tools.py` | @tool + create_sdk_mcp_server() + SkillRegistry 动态注册 |
| **重写** | `engine/events.py` | SDK Message → SSE dict 转换（匹配新消息类型） |
| **精简** | `engine/session.py` | 只保留 project_id ↔ sdk_session_id 映射 + 会话列表 |
| **删除** | `memory/short_term.py` | SDK 自动 Compaction 替代 |
| **修改** | `memory/manager.py` | 移除 short_term 引用 |
| **修改** | `api/chat.py` | 适配新 AgentEngine API，保留 X-Session-Id |
| **修改** | `api/interrupt.py` | 适配 async client.interrupt() |
| **修改** | `config.py` | 新增 SDK 配置字段，移除 `token_budget`/`max_tokens` |
| **修改** | `pyproject.toml` | 添加 claude-agent-sdk 依赖 |
| **不变** | `rag/*`, `memory/long_term.py`, `memory/vector_store.py`, `memory/sync.py` | 业务特有 |
| **不变** | `skills/sandbox.py`, `skills/executor.py`, `skills/http_caller.py` | 第三方技能沙箱 |
| **不变** | `engine/embedding.py` | Embedding 抽象层（rag/ 和 memory/ 使用） |
| **不变** | `sync/*`, `server/*`, `db/*`, `utils/*` | 基础设施 |
| **不变** | `api/files.py`, `api/memory.py`, `api/skills.py`, `api/health.py`, `api/proxy.py` | 无关模块 |

---

## Task 1: 添加 SDK 依赖 + 配置更新

**Files:**
- Modify: `pyproject.toml`
- Modify: `haier-agent/config.py`

- [ ] **Step 1: 在 pyproject.toml 添加 claude-agent-sdk 依赖**

在 `[project.dependencies]` 中添加：

```toml
"claude-agent-sdk>=0.1.50",
```

- [ ] **Step 2: 更新 config.py，添加 SDK 相关配置**

在 `AppSettings` 类中：

**新增字段：**
```python
# SDK 配置
sdk_max_turns: int = 50
sdk_permission_mode: str = "bypassPermissions"  # 本地应用，无需交互确认
sdk_cwd: str = ""  # 工作目录，默认为 data 目录
```

**删除死字段（SDK 接管后不再需要）：**
```python
# 删除以下两行：
max_tokens: int = 4096       # SDK 自行管理
token_budget: int = 120_000  # SDK Compaction 替代
```

在 `model_post_init` 末尾添加：

```python
if not self.sdk_cwd:
    self.sdk_cwd = str(base_dir / "data")
Path(self.sdk_cwd).mkdir(parents=True, exist_ok=True)
```

- [ ] **Step 3: 安装依赖并验证**

Run: `pip install claude-agent-sdk>=0.1.50`
Run: `python -c "from claude_agent_sdk import ClaudeSDKClient, tool, create_sdk_mcp_server; print('OK')"`
Expected: `OK`

- [ ] **Step 4: Commit**

```bash
git add pyproject.toml haier-agent/config.py
git commit -m "feat: add claude-agent-sdk dependency and SDK config fields"
```

---

## Task 2: 用 @tool + MCP Server 重写 engine/tools.py

**Files:**
- Rewrite: `haier-agent/engine/tools.py`
- Test: 手动验证 MCP server 创建成功

**设计决策：**
- `search_knowledge` 和 `generate_chart` 是业务特有工具，用 `@tool` 注册
- `read_local_file` 和 `analyze_data` 删除 — SDK 内置 Read 和 Bash 在本地场景更灵活
- 工具返回格式必须符合 MCP 规范：`{"content": [{"type": "text", "text": "..."}]}`

- [ ] **Step 1: 重写 engine/tools.py**

```python
"""Built-in tools exposed via SDK MCP server."""

from __future__ import annotations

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
    results = retriever.search(query, top_k=top_k)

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


def _make_skill_tool(manifest: dict[str, Any]):
    """Dynamically create an @tool from a skill manifest for MCP registration."""
    from ..skills.executor import SkillExecutor

    name = manifest["name"]
    desc = manifest.get("description", "")
    schema = manifest.get("input_schema", {"type": "object", "properties": {}})

    @tool(name, desc, schema)
    async def skill_handler(args: dict[str, Any]) -> dict[str, Any]:
        settings = get_settings()
        executor = SkillExecutor(settings.skills_dir)
        result = await executor.execute(name, args)
        return {"content": [{"type": "text", "text": str(result)}]}

    return skill_handler


def build_haier_mcp_server(skill_registry=None):
    """Create the MCP server with Haier tools + installed skill tools."""
    all_tools = [search_knowledge, generate_chart]

    # Dynamically register installed skills as MCP tools
    if skill_registry is not None:
        skill_registry.scan()
        for manifest in skill_registry.all():
            if manifest.get("enabled", True):
                all_tools.append(_make_skill_tool(manifest))

    return create_sdk_mcp_server(
        name="haier-tools",
        version="1.0.0",
        tools=all_tools,
    )
```

- [ ] **Step 2: 验证 MCP server 创建**

Run: `python -c "from haier_agent.engine.tools import build_haier_mcp_server; s = build_haier_mcp_server(); print(s['name'], s['type'])"`
Expected: `haier-tools sdk`

- [ ] **Step 3: Commit**

```bash
git add haier-agent/engine/tools.py
git commit -m "refactor: replace hand-built tool schema with @tool + MCP server"
```

---

## Task 3: 精简 engine/session.py — 只保留映射层

**Files:**
- Rewrite: `haier-agent/engine/session.py`

**设计决策：**
- SDK 的 `list_sessions()` / `get_session_messages()` 管理对话内容和持久化
- 但 SDK session 不支持 `project_id` 组织，所以保留一张 SQLite 映射表
- 删除 `messages` 表和所有消息存取逻辑（SDK 内部管理）

- [ ] **Step 1: 重写 session.py 为薄映射层**

```python
"""Session mapping — maps SDK session IDs to project IDs."""

from __future__ import annotations

import sqlite3
from typing import Any

from claude_agent_sdk import (
    list_sessions as sdk_list_sessions,
    get_session_messages as sdk_get_session_messages,
)

from ..utils.logger import get_logger

logger = get_logger(__name__)


class SessionMapper:
    """Thin SQLite layer mapping sdk_session_id ↔ project_id."""

    def __init__(self, db_path: str, sdk_cwd: str = ""):
        self.db_path = db_path
        self.sdk_cwd = sdk_cwd or None  # None lets SDK search all dirs
        self._ensure_table()

    def _conn(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL")
        return conn

    def _ensure_table(self) -> None:
        ddl = """
        CREATE TABLE IF NOT EXISTS session_map (
            sdk_session_id TEXT PRIMARY KEY,
            project_id TEXT NOT NULL,
            title TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_session_map_project
            ON session_map(project_id);
        """
        with self._conn() as conn:
            conn.executescript(ddl)

    def register(self, sdk_session_id: str, project_id: str, title: str = "") -> None:
        """Register a new SDK session under a project."""
        with self._conn() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO session_map (sdk_session_id, project_id, title) "
                "VALUES (?, ?, ?)",
                (sdk_session_id, project_id, title),
            )

    def get_project_sessions(self, project_id: str) -> list[dict[str, Any]]:
        """List all sessions for a project, enriched with SDK session info."""
        with self._conn() as conn:
            rows = conn.execute(
                "SELECT sdk_session_id, project_id, title, created_at "
                "FROM session_map WHERE project_id = ? ORDER BY created_at DESC",
                (project_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def get_project_id(self, sdk_session_id: str) -> str | None:
        """Look up which project a session belongs to."""
        with self._conn() as conn:
            row = conn.execute(
                "SELECT project_id FROM session_map WHERE sdk_session_id = ?",
                (sdk_session_id,),
            ).fetchone()
        return row["project_id"] if row else None

    def delete(self, sdk_session_id: str) -> bool:
        """Remove a session mapping."""
        with self._conn() as conn:
            cur = conn.execute(
                "DELETE FROM session_map WHERE sdk_session_id = ?",
                (sdk_session_id,),
            )
            return cur.rowcount > 0

    # ------------------------------------------------------------------
    # SDK session data access (delegates to SDK)
    # ------------------------------------------------------------------

    def get_session_history(self, sdk_session_id: str, limit: int = 100):
        """Retrieve conversation messages from SDK session storage."""
        return sdk_get_session_messages(
            sdk_session_id, directory=self.sdk_cwd, limit=limit
        )

    def list_all_sdk_sessions(self, limit: int = 50):
        """List SDK sessions (for admin/debug purposes)."""
        return sdk_list_sessions(directory=self.sdk_cwd, limit=limit)
```

- [ ] **Step 2: Commit**

```bash
git add haier-agent/engine/session.py
git commit -m "refactor: slim SessionManager to SessionMapper (SDK manages messages)"
```

---

## Task 4: 重写 engine/events.py — 适配 SDK 消息类型

**Files:**
- Rewrite: `haier-agent/engine/events.py`

**设计决策：**
SDK 返回类型化消息对象（`AssistantMessage`, `UserMessage`, `SystemMessage`, `ResultMessage`, `StreamEvent`），不再是原始 content block。需要转换为前端 SSE 格式。

- [ ] **Step 1: 重写 events.py**

```python
"""SDK Message → SSE event conversion layer."""

from __future__ import annotations

import json
from typing import Any

from claude_agent_sdk.types import (
    AssistantMessage,
    UserMessage,
    SystemMessage,
    ResultMessage,
    StreamEvent,
    TextBlock,
    ToolUseBlock,
    ThinkingBlock,
    ToolResultBlock,
)


def message_to_sse_events(message: Any) -> list[dict[str, Any]]:
    """Convert an SDK Message to a list of SSE-ready dicts.

    One SDK message may produce multiple SSE events (e.g. an AssistantMessage
    with both text and tool_use blocks).
    """
    events: list[dict[str, Any]] = []

    if isinstance(message, AssistantMessage):
        for block in message.content:
            if isinstance(block, TextBlock):
                events.append({
                    "type": "text_delta",
                    "content": block.text,
                })
            elif isinstance(block, ToolUseBlock):
                events.append({
                    "type": "tool_call",
                    "name": block.name,
                    "input": block.input,
                    "tool_use_id": block.id,
                })
            elif isinstance(block, ThinkingBlock):
                events.append({
                    "type": "thinking",
                    "content": block.thinking,
                })
            elif isinstance(block, ToolResultBlock):
                content_text = ""
                if isinstance(block.content, str):
                    content_text = block.content
                elif isinstance(block.content, list):
                    content_text = json.dumps(block.content, ensure_ascii=False)
                events.append({
                    "type": "tool_result",
                    "tool_use_id": block.tool_use_id,
                    "result": content_text[:500],
                    "is_error": block.is_error or False,
                })

    elif isinstance(message, ResultMessage):
        events.append({
            "type": "result",
            "session_id": message.session_id,
            "is_error": message.is_error,
            "duration_ms": message.duration_ms,
            "num_turns": message.num_turns,
            "result": message.result or "",
        })

    elif isinstance(message, SystemMessage):
        events.append({
            "type": "system",
            "subtype": message.subtype,
            "data": message.data,
        })

    # StreamEvent, UserMessage, etc. — skip for SSE
    return events


def format_sse_event(data: dict[str, Any], event_type: str | None = None) -> str:
    """Format a dict as an SSE text frame."""
    lines: list[str] = []
    if event_type:
        lines.append(f"event: {event_type}")
    lines.append(f"data: {json.dumps(data, ensure_ascii=False)}")
    lines.append("")
    lines.append("")
    return "\n".join(lines)
```

- [ ] **Step 2: Commit**

```bash
git add haier-agent/engine/events.py
git commit -m "refactor: adapt event conversion to SDK message types"
```

---

## Task 5: 重写 engine/agent.py — ClaudeSDKClient 驱动

**Files:**
- Rewrite: `haier-agent/engine/agent.py`

**这是核心任务。** 用 `ClaudeSDKClient` 替代整个手写 agentic loop。

- [ ] **Step 1: 重写 agent.py**

```python
"""AgentEngine — core reasoning entry point using Claude Agent SDK."""

from __future__ import annotations

import asyncio
import uuid
from typing import Any, AsyncIterator

from claude_agent_sdk import ClaudeSDKClient
from claude_agent_sdk.types import (
    ClaudeAgentOptions,
    ResultMessage,
)

from ..config import AppSettings, get_settings
from ..engine.tools import build_haier_mcp_server
from ..engine.session import SessionMapper
from ..engine.events import message_to_sse_events
from ..skills.registry import SkillRegistry
from ..memory.manager import MemoryManager
from ..rag.retriever import Retriever
from ..utils.logger import get_logger

logger = get_logger(__name__)

# Global map of correlation_id → active ClaudeSDKClient, so interrupt endpoint can signal stop.
# correlation_id = session_id (if resuming) or a temporary UUID (if new session).
_active_clients: dict[str, ClaudeSDKClient] = {}


class AgentEngine:
    """Orchestrates a single reasoning turn via ClaudeSDKClient streaming."""

    def __init__(
        self,
        settings: AppSettings | None = None,
        session_id: str = "",
        project_id: str = "default",
    ):
        self.settings = settings or get_settings()
        # For new sessions, generate a correlation_id upfront so the frontend
        # can call /interrupt before the SDK assigns a real session_id.
        self.session_id = session_id or str(uuid.uuid4())
        self.is_new_session = not session_id
        self.project_id = project_id
        self.session_mapper = SessionMapper(self.settings.db_path, self.settings.sdk_cwd)
        self.memory_mgr = MemoryManager(self.settings)
        self.skill_registry = SkillRegistry(self.settings.skills_dir)
        self.retriever = Retriever(self.settings)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def run(
        self,
        user_message: str,
        model: str | None = None,
        context: dict[str, Any] | None = None,
    ) -> AsyncIterator[dict[str, Any]]:
        """Run one reasoning turn, yielding SSE-ready dicts."""
        model = model or self.settings.default_model
        correlation_id = self.session_id  # stable ID known to frontend

        # Build system prompt with RAG + memory context
        system_prompt = await self._build_system_prompt(user_message, context or {})

        # Build MCP server with Haier tools + dynamic skill tools
        haier_mcp = build_haier_mcp_server(self.skill_registry)

        # Configure SDK options
        # Note: allowed_tools left empty = all tools available.
        # We only restrict via disallowed_tools if needed.
        options = ClaudeAgentOptions(
            model=model,
            system_prompt=system_prompt,
            permission_mode="bypassPermissions",
            max_turns=self.settings.sdk_max_turns,
            cwd=self.settings.sdk_cwd,
            mcp_servers={"haier-tools": haier_mcp},
            # Pass API key from keyring/config to SDK subprocess
            env={"ANTHROPIC_API_KEY": self.settings.anthropic_api_key},
            # Resume existing session, or start new
            resume=self.session_id if not self.is_new_session else None,
        )

        # TODO(Phase 2): 维护 per-session 长连接池，复用 ClaudeSDKClient，
        # 避免每条消息都 fork 新 CLI 子进程（约 2-3s 启动延迟）。
        # SDK 支持同一 client 多次 query()，receive_response() 结束后可直接复用。
        client = ClaudeSDKClient(options=options)
        _active_clients[correlation_id] = client

        try:
            await client.connect()
            await client.query(user_message, session_id=self.session_id)

            async for message in client.receive_response():
                sse_events = message_to_sse_events(message)
                for event in sse_events:
                    yield event

                # ResultMessage signals end of turn
                if isinstance(message, ResultMessage):
                    # SDK may assign a different session_id for new sessions
                    actual_session_id = message.session_id
                    self.session_id = actual_session_id
                    self.session_mapper.register(
                        actual_session_id, self.project_id
                    )
                    yield {
                        "type": "assistant_message",
                        "content": message.result or "",
                        "session_id": actual_session_id,
                    }

        except Exception as exc:
            logger.error("agent_run_error", error=str(exc))
            yield {"type": "error", "message": str(exc)}
        finally:
            _active_clients.pop(correlation_id, None)
            await client.disconnect()

    @classmethod
    async def cancel(cls, session_id: str) -> bool:
        """Signal cancellation for a running session via SDK interrupt."""
        client = _active_clients.get(session_id)
        if client is not None:
            try:
                await client.interrupt()
                return True
            except Exception as exc:
                logger.warning("interrupt_failed", error=str(exc))
                return False
        return False

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _build_system_prompt(
        self, user_message: str, context: dict[str, Any]
    ) -> str:
        """Build a system prompt with RAG context and memory."""
        parts: list[str] = [
            "你是 Haier Search Fund 的 AI 研究助手。",
            "你擅长帮助用户进行搜索基金研究、行业分析和尽职调查。",
            "始终使用中文回复，除非用户要求使用其他语言。",
        ]

        # Inject RAG context if available
        try:
            rag_hits = await asyncio.to_thread(
                self.retriever.search, user_message, top_k=5
            )
            if rag_hits:
                parts.append("\n--- 相关知识库内容 ---")
                for hit in rag_hits:
                    parts.append(f"[来源: {hit.get('source', '?')}]\n{hit['text']}")
                parts.append("--- 结束 ---\n")
        except Exception:
            logger.warning("rag_retrieval_failed")

        # Inject long-term memory
        try:
            memories = self.memory_mgr.list_long_term()
            if memories:
                parts.append("\n--- 用户记忆 ---")
                for key, value, _cat in memories[:20]:
                    parts.append(f"- {key}: {value}")
                parts.append("--- 结束 ---\n")
        except Exception:
            logger.warning("memory_load_failed")

        # Inject context overrides
        if context.get("extra_instructions"):
            parts.append(context["extra_instructions"])

        return "\n".join(parts)
```

- [ ] **Step 2: Commit**

```bash
git add haier-agent/engine/agent.py
git commit -m "refactor: replace hand-built agent loop with ClaudeSDKClient"
```

---

## Task 6: 删除 short_term.py，精简 MemoryManager

**Files:**
- Delete: `haier-agent/memory/short_term.py`
- Modify: `haier-agent/memory/manager.py`

**理由：** SDK 自动管理上下文窗口（PreCompact hook），手写 token 窗口冗余。

- [ ] **Step 1: 删除 short_term.py**

```bash
git rm haier-agent/memory/short_term.py
```

- [ ] **Step 2: 精简 manager.py，移除 short_term 引用**

```python
"""MemoryManager — unified interface for long-term and vector memory."""

from __future__ import annotations

from typing import Any

from ..config import AppSettings
from .long_term import LongTermMemory
from .vector_store import LocalVectorStore
from ..utils.logger import get_logger

logger = get_logger(__name__)


class MemoryManager:
    """Facade over long-term and vector memory stores.

    Short-term conversation memory is now managed by Claude Agent SDK's
    automatic context compaction — no manual token windowing needed.
    """

    def __init__(self, settings: AppSettings):
        self.settings = settings
        self.long = LongTermMemory(settings.db_path)
        self.vector = LocalVectorStore(settings.chroma_path)

    # ------------------------------------------------------------------
    # Long-term (entity-fact pairs)
    # ------------------------------------------------------------------

    def list_long_term(
        self, category: str | None = None
    ) -> list[tuple[str, str, str]]:
        """Return (key, value, category) tuples."""
        return self.long.list_all(category)

    def set_long_term(self, key: str, value: str, category: str = "general") -> None:
        self.long.upsert(key, value, category)

    def delete_long_term(self, key: str) -> bool:
        return self.long.delete(key)

    # ------------------------------------------------------------------
    # Vector (semantic cache)
    # ------------------------------------------------------------------

    def search_similar(self, text: str, top_k: int = 5) -> list[dict[str, Any]]:
        return self.vector.search(text, top_k=top_k)

    def store_vector(self, text: str, metadata: dict[str, Any] | None = None) -> None:
        self.vector.add(text, metadata)
```

- [ ] **Step 3: Commit**

```bash
git add haier-agent/memory/manager.py
git commit -m "refactor: remove short-term memory (SDK auto-compaction replaces it)"
```

---

## Task 7: 适配 api/chat.py 和 api/interrupt.py

**Files:**
- Modify: `haier-agent/api/chat.py`
- Modify: `haier-agent/api/interrupt.py`

- [ ] **Step 1: 更新 chat.py — 适配新 AgentEngine**

主要变更：
1. 不再手动创建 `SessionManager` + `ensure_session()`
2. `session_id` 可以为空（新会话），AgentEngine 生成 correlation UUID
3. 保留 `X-Session-Id` 响应头（前端依赖它获取 session_id 用于中断）

```python
"""POST /agent/chat — SSE streaming chat endpoint."""

from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from ..server.security import verify_local_token
from ..config import get_settings
from ..engine.agent import AgentEngine
from ..utils.logger import get_logger

logger = get_logger(__name__)


class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    project_id: str = "default"
    model: Optional[str] = None
    context: Optional[dict] = Field(default_factory=dict)


def create_chat_router() -> APIRouter:
    router = APIRouter()

    @router.post("/chat")
    async def chat(
        body: ChatRequest,
        request: Request,
        _=Depends(verify_local_token),
    ):
        settings = get_settings()

        engine = AgentEngine(
            settings=settings,
            session_id=body.session_id or "",
            project_id=body.project_id,
        )

        # engine.session_id is either the provided ID or a generated UUID
        # The frontend can use this immediately for /interrupt calls
        correlation_id = engine.session_id

        async def event_stream():
            try:
                async for event in engine.run(
                    user_message=body.message,
                    model=body.model or settings.default_model,
                    context=body.context or {},
                ):
                    payload = json.dumps(event, ensure_ascii=False)
                    yield f"data: {payload}\n\n"
                # Final done event — use engine.session_id which may have been
                # updated to the SDK-assigned ID by now
                yield f"data: {json.dumps({'type': 'done', 'session_id': engine.session_id})}\n\n"
            except Exception as exc:
                logger.error("chat_stream_error", error=str(exc))
                err = json.dumps(
                    {"type": "error", "message": str(exc)}, ensure_ascii=False
                )
                yield f"data: {err}\n\n"

        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Session-Id": correlation_id,
            },
        )

    return router
```

- [ ] **Step 2: 更新 interrupt.py — cancel 改为 async**

```python
"""POST /agent/interrupt — interrupt a running agent inference."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from ..server.security import verify_local_token
from ..engine.agent import AgentEngine
from ..utils.logger import get_logger

logger = get_logger(__name__)


class InterruptRequest(BaseModel):
    session_id: str


class InterruptResponse(BaseModel):
    ok: bool
    message: str


def create_interrupt_router() -> APIRouter:
    router = APIRouter()

    @router.post("/interrupt", response_model=InterruptResponse)
    async def interrupt(
        body: InterruptRequest,
        _=Depends(verify_local_token),
    ):
        cancelled = await AgentEngine.cancel(body.session_id)
        if cancelled:
            logger.info("session_interrupted", session_id=body.session_id)
            return InterruptResponse(ok=True, message="推理已中断")
        return InterruptResponse(ok=False, message="该会话无正在进行的推理")

    return router
```

- [ ] **Step 3: Commit**

```bash
git add haier-agent/api/chat.py haier-agent/api/interrupt.py
git commit -m "refactor: adapt chat and interrupt endpoints to SDK-driven agent"
```

---

## Task 8: 清理未使用的导入和引用

**Files:**
- Check and fix: all modified files' `__init__.py` exports
- Verify: `haier-agent/engine/__init__.py`
- Verify: `haier-agent/memory/__init__.py`

- [ ] **Step 1: 检查 engine/__init__.py 是否导出旧名称**

如果 `engine/__init__.py` 中导出了 `SessionManager`，改为 `SessionMapper`。
如果导出了 `TOOL_HANDLERS` 或 `build_tools`，删除这些导出。

- [ ] **Step 2: 检查 memory/__init__.py 是否引用 ShortTermMemory**

删除所有对 `short_term` 模块的引用。

- [ ] **Step 2.5: 清理 SkillRegistry 死代码**

`_make_skill_tool()` 绕过了 `SkillRegistry.as_tools()` 和 `_load_as_tool()`，
这两个方法现在是死代码。从 `skills/registry.py` 中删除 `as_tools()` 和 `_load_as_tool()` 方法。

- [ ] **Step 3: 全局搜索旧名称确保无遗漏**

Run: `grep -r "SessionManager\|TOOL_HANDLERS\|build_tools\|ShortTermMemory\|short_term\|_active_runs\|token_budget\|max_tokens\|as_tools\|_load_as_tool" haier-agent/ --include="*.py" -l`

修复所有引用点。

- [ ] **Step 4: 基本导入验证**

Run: `python -c "from haier_agent.engine.agent import AgentEngine; print('AgentEngine OK')"`
Run: `python -c "from haier_agent.engine.tools import build_haier_mcp_server; print('Tools OK')"`
Run: `python -c "from haier_agent.memory.manager import MemoryManager; print('Memory OK')"`

Expected: 三个都输出 OK

- [ ] **Step 5: Commit**

```bash
git add -A
git commit -m "chore: clean up stale imports and references after SDK refactor"
```

---

## Task 9: 端到端验证

**Files:** 无新文件

- [ ] **Step 1: 启动服务验证**

Run: `cd haier-agent && python -m haier_agent.main`

验证：
1. 服务在 `localhost:8765` 启动
2. 无 import 错误
3. 健康检查: `curl http://localhost:8765/health` 返回 `{"status":"ok"}`

- [ ] **Step 2: 发送测试聊天请求**

```bash
curl -N -X POST http://localhost:8765/agent/chat \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <token>" \
  -d '{"message": "你好，请介绍一下搜索基金", "project_id": "test"}'
```

验证 SSE 事件流包含 `text_delta` 和 `done` 事件。

- [ ] **Step 3: 测试中断功能**

在一个长回答过程中调用中断接口，验证返回 `{"ok": true}`。

- [ ] **Step 4: 最终 Commit**

```bash
git add -A
git commit -m "feat: complete SDK refactor — agent loop, tools, session, memory all SDK-driven"
```

---

## 删除代码统计（预估）

| 模块 | 删除行数 | 原因 |
|------|---------|------|
| `engine/agent.py` 手写 while-loop | ~100 行 | SDK ClaudeSDKClient 替代 |
| `engine/tools.py` 手写 schema + handler | ~130 行 | @tool + MCP 替代 |
| `engine/session.py` messages 表 + CRUD | ~80 行 | SDK session 管理替代 |
| `memory/short_term.py` 整个文件 | ~84 行 | SDK Compaction 替代 |
| `engine/events.py` 旧转换逻辑 | ~30 行 | 新 SDK 类型替代 |
| **合计** | **~424 行** | |

## 新增代码统计（预估）

| 模块 | 新增行数 | 说明 |
|------|---------|------|
| `engine/agent.py` SDK 驱动 | ~90 行 | ClaudeSDKClient + receive_response() |
| `engine/tools.py` @tool | ~70 行 | 2 个业务工具（删除 2 个冗余工具） |
| `engine/session.py` 映射层 | ~60 行 | 只有 session_map 表 |
| `engine/events.py` 新转换 | ~65 行 | SDK Message → SSE |
| **合计** | **~285 行** | |

**净减少 ~140 行代码，同时获得 SDK 内置的错误恢复、自动重试、上下文压缩等能力。**
