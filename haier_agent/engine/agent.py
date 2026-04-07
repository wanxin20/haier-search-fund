"""AgentEngine — core reasoning entry point using Claude Agent SDK."""

from __future__ import annotations

import asyncio
import logging
import os
import sys
import uuid
from pathlib import Path
from typing import Any, AsyncIterator

from claude_agent_sdk import (
    CLIConnectionError,
    CLINotFoundError,
    ProcessError,
)
from claude_agent_sdk.types import (
    AssistantMessage,
    ClaudeAgentOptions,
    RateLimitEvent,
    ResultMessage,
    StreamEvent,
)
from .client_pool import pool

from ..config import AppSettings, get_settings, get_project_data_dir, register_project_name
from ..engine.session import SessionMapper
from ..engine.agent_defs import build_agents
from ..engine.events import SSEEventConverter
from ..engine.hooks import build_hooks
from ..engine.tools import build_mcp_servers
from ..errors import AgentError
from ..skills.loader import scan_claude_skills_dir
from ..utils.logger import get_logger

logger = get_logger(__name__)

class AgentEngine:
    """Orchestrates a single reasoning turn via ClaudeSDKClient streaming."""

    def __init__(
        self,
        settings: AppSettings | None = None,
        session_id: str = "",
        project_id: str = "default",
        user_id: str = "",
    ):
        self.settings = settings or get_settings()
        self._original_session_id = session_id
        self.session_id = session_id or str(uuid.uuid4())
        self.project_id = project_id
        self.user_id = user_id
        # _project_cwd 延迟到 run() 中确定——需要先注册项目名称再创建目录
        self._project_cwd: str = ""
        self.session_mapper = SessionMapper(self.settings.db_path)
        self._session_title = ""
        self._event_converter = SSEEventConverter()

    def _resolve_cli_path(self) -> str | None:
        """查找 Claude Code CLI 路径。优先级：配置 > 内嵌 > exe 同目录 > 系统 PATH。"""
        if self.settings.sdk_cli_path:
            return self.settings.sdk_cli_path
        if getattr(sys, 'frozen', False):
            cli_name = "claude.exe" if sys.platform == "win32" else "claude"
            meipass = Path(getattr(sys, '_MEIPASS', ''))
            bundled = meipass / cli_name
            if bundled.exists():
                return str(bundled)
            beside = Path(sys.executable).parent / cli_name
            if beside.exists():
                return str(beside)
        return None

    @staticmethod
    def _setup_git_bash_env() -> None:
        """Windows 上自动设置 CLAUDE_CODE_GIT_BASH_PATH（如未设置）。"""
        if sys.platform != "win32":
            return
        if os.environ.get("CLAUDE_CODE_GIT_BASH_PATH"):
            return
        # 1. PyInstaller 内嵌的 gitbash
        meipass = Path(getattr(sys, '_MEIPASS', ''))
        bundled = meipass / "gitbash" / "bin" / "bash.exe"
        if bundled.exists():
            os.environ["CLAUDE_CODE_GIT_BASH_PATH"] = str(bundled)
            return
        # 2. 常见安装路径
        for git_dir in [
            Path("C:/Program Files/Git"),
            Path("D:/Git"),
            Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Git",
        ]:
            bash = git_dir / "bin" / "bash.exe"
            if bash.exists():
                os.environ["CLAUDE_CODE_GIT_BASH_PATH"] = str(bash)
                return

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
        self._setup_git_bash_env()
        model = model or self.settings.default_model

        # 注册项目名称 → 目录名映射，必须在创建项目目录之前
        ctx = context or {}
        project_name = ctx.get("project_name")
        if project_name and self.project_id != "default":
            register_project_name(self.project_id, project_name)

        # 预下载用户引用的附件，将解析后的文本注入 context
        attached = ctx.get("attached_files")
        if attached:
            logger.info("prefetch_check",
                         attached_count=len(attached) if isinstance(attached, list) else 0)
        if isinstance(attached, list) and attached:
            file_names = ", ".join(f.get("name", "") for f in attached)
            yield {"type": "status", "message": f"正在读取文件: {file_names}"}
            await self._prefetch_attached_files(ctx)
            # 统计结果
            success_count = sum(1 for f in attached if f.get("_parsed_ok"))
            total = len(attached)
            if success_count == total:
                yield {"type": "status", "message": f"已读取 {success_count} 个文件"}
            elif success_count > 0:
                yield {"type": "status", "message": f"已读取 {success_count}/{total} 个文件，部分读取失败"}
            else:
                yield {"type": "status", "message": "文件读取失败，跳过文件内容"}
            # 清除 status（模型即将开始输出）
            yield {"type": "status", "message": ""}

        # 确定项目工作目录并创建（此时 .index.json 已有映射，目录以项目名命名）
        self._project_cwd = str(get_project_data_dir(self.project_id, create=True))
        self.session_mapper.sdk_cwd = self._project_cwd
        correlation_id = self.session_id
        is_continuation = bool(self._original_session_id)
        if not is_continuation:
            self._session_title = user_message[:50]

        agents = build_agents()
        mcp = build_mcp_servers()
        system_prompt = self._build_system_prompt(
            user_message, ctx, agents=agents,
            is_continuation=is_continuation,
        )
        cli_path = self._resolve_cli_path()

        # 显式传递 CLAUDE_CONFIG_DIR：SDK 的 subprocess 合并 env 时会覆盖继承值，
        # 确保即使 SDK 内部 env 处理逻辑变化，session 文件仍写入 .haier-agent/engine/。
        sdk_env: dict[str, str] = {
            k: v for k, v in {
                "ANTHROPIC_API_KEY": self.settings.anthropic_api_key,
                "ANTHROPIC_BASE_URL": self.settings.anthropic_base_url,
                "ANTHROPIC_SMALL_FAST_MODEL": model,
                "CLAUDE_CONFIG_DIR": os.environ.get("CLAUDE_CONFIG_DIR", ""),
            }.items() if v
        }

        options = ClaudeAgentOptions(
            model=model,
            system_prompt=system_prompt,
            permission_mode=self.settings.sdk_permission_mode,
            max_turns=self.settings.sdk_max_turns,
            cwd=self._project_cwd,
            cli_path=cli_path,
            setting_sources=["user"],
            env=sdk_env,
            resume=self.session_id if is_continuation else None,
            continue_conversation=is_continuation,
            # ── 推理增强（留空的参数不传，兼容非 Claude API）──
            **({"thinking": {"type": self.settings.sdk_thinking}}
               if self.settings.sdk_thinking else {}),
            fallback_model=self.settings.sdk_fallback_model or None,
            max_budget_usd=self.settings.sdk_max_budget_usd or None,
            stderr=lambda line: logger.debug("sdk_stderr", line=line.rstrip()),
            # ── 工具拦截 + 子 Agent + MCP 工具 ──
            hooks=build_hooks(),
            agents=agents,
            **({"mcp_servers": mcp} if mcp else {}),
        )

        logger.info(
            "agent_run_start",
            session_id=self.session_id,
            project_id=self.project_id,
            cwd=self._project_cwd,
            use_resume=is_continuation,
            model=model,
        )

        try:
            client = await pool.acquire(correlation_id, options)
            try:
                # 有附件时用结构化消息（伪装 tool_result），无附件时用纯字符串
                prompt = self._build_query_prompt(user_message, ctx, self.session_id)
                await client.query(prompt, session_id=self.session_id)

                response_parts: list[str] = []
                # 跟踪是否已通过 StreamEvent 流式输出了文本，
                # 若是则跳过 AssistantMessage 里的重复 text 事件
                streamed_text = False
                # 记录 SDK 实际使用的模型名（从 AssistantMessage.model 获取）
                actual_model: str | None = None

                async for message in client.receive_response():
                    # ── 限流事件：纯日志，不 yield（CLI 自行重试）──
                    if isinstance(message, RateLimitEvent):
                        info = message.rate_limit_info
                        if info.status == "allowed_warning":
                            logger.info("rate_limit_warning",
                                        utilization=info.utilization)
                        elif info.status == "rejected":
                            logger.warning("rate_limited",
                                           resets_at=info.resets_at,
                                           rate_type=info.rate_limit_type)
                        continue

                    msg_type_name = type(message).__name__
                    if logger.isEnabledFor(logging.DEBUG):
                        logger.debug(
                            "sdk_message",
                            msg_type=msg_type_name,
                            preview=str(message)[:300],
                        )
                    if isinstance(message, StreamEvent):
                        streamed_text = True
                    if isinstance(message, AssistantMessage):
                        actual_model = getattr(message, "model", None) or actual_model

                    sse_events = self._event_converter.convert(message)
                    if sse_events and logger.isEnabledFor(logging.DEBUG):
                        logger.debug(
                            "sse_events_produced",
                            msg_type=msg_type_name,
                            count=len(sse_events),
                            events=[
                                {k: v for k, v in e.items() if k in ("type", "call_id", "tool")}
                                for e in sse_events
                            ],
                        )
                    for event in sse_events:
                        event_type = event.get("type")
                        if event_type == "text":
                            # 流式模式下 AssistantMessage 的完整文本是重复内容：
                            # 跳过 yield（前端已通过 StreamEvent 收到），但也不追加到 response_parts
                            if streamed_text and not isinstance(message, StreamEvent):
                                continue
                            response_parts.append(event.get("content", ""))
                        yield event

                    if isinstance(message, ResultMessage):
                        actual_session_id = message.session_id
                        self.session_id = actual_session_id
                        self.session_mapper.register(
                            actual_session_id, self.project_id,
                            title=self._session_title,
                            user_id=self.user_id,
                        )
                        # 注册别名：actual_session_id 也指向同一个 pool entry，
                        # 使 interrupt 和后续请求均可通过任一 ID 找到客户端
                        if actual_session_id != correlation_id:
                            pool.register_alias(actual_session_id, correlation_id)
                        yield {
                            "type": "session",
                            "session_id": actual_session_id,
                        }
                        usage = getattr(message, "usage", None)
                        if usage:
                            _get = usage.get if isinstance(usage, dict) else lambda k, d=0: getattr(usage, k, d)
                            _in_tok = _get("input_tokens", 0)
                            _out_tok = _get("output_tokens", 0)
                            usage_event: dict[str, Any] = {
                                "type": "usage",
                                "input_tokens": _in_tok,
                                "output_tokens": _out_tok,
                                "final": True,
                            }
                            cost = getattr(message, "total_cost_usd", None)
                            if cost is not None:
                                usage_event["total_cost_usd"] = cost
                            if actual_model:
                                usage_event["model"] = actual_model
                            yield usage_event
                            # 持久化 usage 到 SQLite（线程池，避免阻塞事件循环）
                            _sid, _cost, _model = actual_session_id, cost or 0, actual_model or ""
                            asyncio.get_running_loop().run_in_executor(
                                None,
                                lambda sid=_sid, it=_in_tok, ot=_out_tok, c=_cost, m=_model:
                                    self.session_mapper.update_usage(
                                        sid, input_tokens=it, output_tokens=ot,
                                        cost_usd=c, model=m,
                                    ),
                            )

            finally:
                # 本轮对话结束，标记为空闲（进程保留在池中供下轮复用）
                pool.release(correlation_id)
        except CLINotFoundError as exc:
            logger.error("sdk_cli_not_found", error=str(exc))
            yield {"type": "error", "message": "推理引擎未安装", "code": "SDK_NOT_FOUND"}
        except (CLIConnectionError, ProcessError) as exc:
            # 连接失败或进程崩溃：从池中驱逐已死客户端，下次请求会自动重建
            await pool.evict(correlation_id)
            if isinstance(exc, CLIConnectionError):
                logger.error("sdk_connection_failed", error=str(exc))
                yield {"type": "error", "message": "推理引擎连接失败", "code": "SDK_CONNECTION"}
            else:
                logger.error("sdk_process_error", error=str(exc), exit_code=exc.exit_code)
                yield {"type": "error", "message": f"推理引擎进程异常: {exc}", "code": "SDK_PROCESS"}
        except Exception as exc:
            error_msg = str(exc)
            logger.error("agent_run_error", error=error_msg)
            code = getattr(exc, "code", "UNKNOWN") if isinstance(exc, AgentError) else "UNKNOWN"
            yield {"type": "error", "message": error_msg, "code": code}

    @classmethod
    async def cancel(cls, session_id: str) -> bool:
        """Signal cancellation for a running session via SDK interrupt."""
        client = pool.get_client(session_id)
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

    # 附件预下载总超时（秒），超时后跳过未完成的文件，不阻塞模型启动
    _PREFETCH_TIMEOUT = 15

    async def _prefetch_attached_files(self, context: dict[str, Any]) -> None:
        """预下载用户引用的附件，将解析结果写入各条目。

        整体超时 _PREFETCH_TIMEOUT 秒，超时后未完成的文件标记为失败。
        使用共享 httpx.AsyncClient 复用连接池 + 全局 LRU 缓存。
        """
        attached = context.get("attached_files")
        if not attached or not isinstance(attached, list):
            return

        import httpx
        from .file_fetcher import fetch_and_parse

        server_url = self.settings.server_url
        tasks = []
        valid_indices: list[int] = []

        async with httpx.AsyncClient(timeout=None) as client:
            for i, f in enumerate(attached):
                file_id = f.get("file_id", "")
                name = f.get("name", "")
                if file_id and name:
                    tasks.append(fetch_and_parse(client, server_url, file_id, name))
                    valid_indices.append(i)

            if not tasks:
                return

            try:
                results = await asyncio.wait_for(
                    asyncio.gather(*tasks, return_exceptions=True),
                    timeout=self._PREFETCH_TIMEOUT,
                )
            except asyncio.TimeoutError:
                logger.warning("附件预下载整体超时 (%ds)", self._PREFETCH_TIMEOUT)
                for idx in valid_indices:
                    if "_parsed_content" not in attached[idx]:
                        attached[idx]["_parsed_content"] = "文件读取超时"
                        attached[idx]["_parsed_ok"] = False
                return

            for idx, result in zip(valid_indices, results):
                if isinstance(result, Exception):
                    logger.warning("附件预下载异常: %s", result)
                    attached[idx]["_parsed_content"] = f"文件获取失败: {result}"
                    attached[idx]["_parsed_ok"] = False
                else:
                    attached[idx]["_parsed_content"] = result.content
                    attached[idx]["_parsed_ok"] = result.ok
                    attached[idx]["_content_type"] = result.content_type
                    attached[idx]["_media_type"] = result.media_type
                    attached[idx]["_truncated"] = result.truncated

    @staticmethod
    def _build_query_prompt(
        user_message: str, context: dict[str, Any], session_id: str,
    ) -> str | AsyncIterator[dict[str, Any]]:
        """构建发给 SDK 的 prompt。

        无附件 → 返回纯字符串。
        有附件 → 返回 AsyncIterable，将文件内容伪装为 Read 工具的 tool_result，
        模型会认为文件已读取过，不会再调工具。支持文本和图片两种内容类型。
        """
        attached = context.get("attached_files")
        if not attached or not isinstance(attached, list):
            return user_message

        # 收集成功解析的文件
        parsed_files: list[dict[str, Any]] = []
        for f in attached:
            if f.get("_parsed_ok"):
                parsed_files.append({
                    "name": f.get("name", ""),
                    "content": f.get("_parsed_content", ""),
                    "content_type": f.get("_content_type", "text"),
                    "media_type": f.get("_media_type", ""),
                    "truncated": f.get("_truncated", False),
                })

        if not parsed_files:
            return user_message

        # 有附件：构造结构化消息流
        async def _message_stream() -> AsyncIterator[dict[str, Any]]:
            content_blocks: list[dict[str, Any]] = []

            for i, pf in enumerate(parsed_files):
                tool_id = f"prefetch_file_{i}"
                name = pf["name"]

                # 伪造 tool_use：模拟 Read 工具调用
                content_blocks.append({
                    "type": "tool_use",
                    "id": tool_id,
                    "name": "Read",
                    "input": {"file_path": name},
                })

                if pf["content_type"] == "image":
                    # 图片：tool_result 包含 image block
                    content_blocks.append({
                        "type": "tool_result",
                        "tool_use_id": tool_id,
                        "content": [
                            {"type": "image", "source": {
                                "type": "base64",
                                "media_type": pf["media_type"],
                                "data": pf["content"],
                            }},
                            {"type": "text", "text": f"[图片文件: {name}]"},
                        ],
                    })
                else:
                    # 文本：tool_result 为纯文本
                    result_text = pf["content"]
                    if pf["truncated"]:
                        result_text += (
                            f"\n\n[文件已截断，仅显示前 {len(pf['content'])} 字符。"
                            "如需查看更多内容，请使用 Read 工具指定 offset 和 limit 读取后续部分。]"
                        )
                    content_blocks.append({
                        "type": "tool_result",
                        "tool_use_id": tool_id,
                        "content": result_text,
                    })

            # 最后追加用户的文本消息
            content_blocks.append({"type": "text", "text": user_message})

            yield {
                "type": "user",
                "message": {"role": "user", "content": content_blocks},
                "parent_tool_use_id": None,
                "session_id": session_id,
            }

        return _message_stream()

    def _build_system_prompt(
        self, user_message: str, context: dict[str, Any],
        *, agents: dict[str, Any] | None = None,
        is_continuation: bool = False,
    ) -> str:
        """构建 system prompt — 静态层（prompt cache 友好）+ 动态层。"""

        # ── 静态层：跨请求保持文本完全一致，API 自动缓存前缀 ──────
        parts: list[str] = [
            "你是 Haier Search Fund 的 AI 研究助手。",
            "你擅长帮助用户进行搜索基金研究、行业分析和尽职调查。",
            "始终使用中文回复，除非用户要求使用其他语言。",
            "",
            "## 推理纪律",
            "",
            "1. **先检索再回答** — 涉及具体数据时，"
            "先用 WebSearch 搜索公开信息或用 Read 读取项目文件，不要凭记忆编造数据。",
            "",
            "2. **区分事实与推断** — 标注「据检索」和「据分析推断」，投资决策不容模糊。",
            "",
            "3. **数据溯源** — 引用数据时附带来源（文件名、URL、页码）。",
            "",
            "4. **不确定性声明** — 资料不足以支撑结论时明确说明，并建议需要补充的信息。",
            "",
            "5. **验证闭环** — 生成报告后自检是否遗漏关键维度"
            "（竞争格局、风险因素、退出路径、估值假设）。",
            "",
            "6. **产物质量** — 生成的报告、表格等文件必须结构完整、格式规范。"
            "使用 Write 工具保存到当前目录，用户可在项目空间查看。"
            "请将产物文件直接写到当前目录或其子目录，不要使用绝对路径。",
            "",
            "## 工作目录",
            "",
            "你的当前工作目录是本项目的专属数据沙箱，按项目隔离。",
            "此目录不包含技能文件——请勿用 Glob/Bash 搜索技能，直接参考下方列表。",
        ]

        # 子 Agent 列表动态生成，避免手动维护重复描述
        if agents:
            parts.extend([
                "",
                "## 专业分工",
                "",
                "复杂任务可调度专业子 Agent：",
                *(f"- {name}: {defn.description}" for name, defn in agents.items()),
                "",
                "使用 Agent 工具调度，提供完整任务描述（包含数据来源和输出要求）。",
                "简单问题直接回答，不要过度委托。",
            ])

        # 技能列表（30s 缓存，变化频率低，视为准静态）
        skill_lines = [
            f"- /{m['name']}: {m.get('description', '')}"
            for m in scan_claude_skills_dir()
        ]
        if skill_lines:
            parts.extend([
                "",
                "## 可用技能（必须通过 Skill 工具调用）",
                "",
                "重要：调用技能时，必须使用 Skill 工具，参数 skill 填技能名称（不带 /）。",
                "示例：Skill(skill=\"docx\", args=\"创建报告...\")。",
                "绝对不要直接把技能名称当作工具名来调用。",
                "调用 Skill 工具后，系统会返回该技能的完整操作手册，严格按照手册执行。",
                "技能手册中提到的脚本文件位于手册开头标注的 Base directory 下。",
                "",
                *skill_lines,
            ])

        # ── 动态层：每次请求可能不同 ────────────────────────────
        project_name = context.get("project_name")
        project_stage = context.get("project_stage")
        project_industry = context.get("project_industry")
        if project_name or project_stage or project_industry:
            parts.append("\n## 当前项目")
            if project_name:
                parts.append(f"- 项目名称: {project_name}")
            if project_stage:
                parts.append(f"- 阶段: {project_stage}")
            if project_industry:
                parts.append(f"- 行业: {project_industry}")

        # 文件内容在 _build_user_message() 中注入 user message（非 system prompt）

        if context.get("extra_instructions"):
            parts.append(f"\n## 补充指令\n{context['extra_instructions']}")

        return "\n".join(parts)
