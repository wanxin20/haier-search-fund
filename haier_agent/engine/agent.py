"""AgentEngine — core reasoning entry point using Claude Agent SDK."""

from __future__ import annotations

import asyncio
import logging
import os
import sys
import uuid
from datetime import datetime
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
from ..engine.session import SessionMapper, sdk_session_file_path
from ..engine.agent_defs import build_agents
from ..engine.events import SSEEventConverter
from ..engine.hooks import build_hooks
from ..engine.prompt_loader import load_main_prompt
from ..engine.tools import build_mcp_servers
from ..errors import AgentError
from ..skills.loader import scan_claude_skills_dir
from ..utils.logger import get_logger

logger = get_logger(__name__)

# 记忆提取使用的轻量模型
_MEMORY_EXTRACTION_MODEL = "claude-haiku-4-5-20251001"

# 仅在 Anthropic 官方后端生效的 server-side 工具。
# WebSearch 通过嵌套对话带 web_search_20250305 schema 调用 Anthropic 服务端实现，
# 第三方网关（MiniMax、DeepSeek 等）不识别此 schema，会返回
# "invalid params, function name or parameters is empty"，陷入重试死循环。
# WebFetch 是纯客户端实现（fetch URL + 普通摘要对话），在第三方网关上可用，不在此列。
_ANTHROPIC_ONLY_TOOLS = ("WebSearch",)


def _is_anthropic_backend(base_url: str) -> bool:
    """判断 base_url 是否为 Anthropic 官方后端（留空视为官方默认）。"""
    if not base_url:
        return True
    return "anthropic.com" in base_url.lower()

# 会话级已注入文件跟踪：session_id → set[file_id]
# 同一会话中重复引用的文件只注入一次完整内容，后续返回 "already_read" 提示
_session_injected_files: dict[str, set[str]] = {}
_MAX_TRACKED_SESSIONS = 200  # 防止无限增长


def _track_injected_file(session_id: str, file_id: str) -> None:
    """记录某 session 已注入的 file_id。"""
    if len(_session_injected_files) > _MAX_TRACKED_SESSIONS:
        # 简单驱逐：删最早的一半
        keys = list(_session_injected_files.keys())
        for k in keys[:len(keys) // 2]:
            del _session_injected_files[k]
    _session_injected_files.setdefault(session_id, set()).add(file_id)


def _is_file_already_injected(session_id: str, file_id: str) -> bool:
    """检查文件是否已在此 session 中注入过。"""
    return file_id in _session_injected_files.get(session_id, set())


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
        """查找 Claude Code CLI 路径。优先级：配置 > 内嵌(newclaw-engine) > exe 同目录 > 系统 PATH。

        打包后查找 newclaw-engine.exe（重命名后的 CLI）；兼容老产物 gos-engine.exe；
        开发环境回退到原始 claude.exe，确保开发/生产都能正常运行。

        内嵌路径候选顺序（仅 frozen）：
        1. _MEIPASS/runtime/bin/newclaw-engine.exe — 当前 onedir 位置（嵌深 2 层）
        2. _MEIPASS/newclaw-engine.exe           — 旧位置（历史 onefile 产物）
        3. exe 同目录                             — 极端兜底
        """
        if self.settings.sdk_cli_path:
            return self.settings.sdk_cli_path
        if getattr(sys, 'frozen', False):
            ext = ".exe" if sys.platform == "win32" else ""
            # newclaw-engine 是当前命名；保留 gos-engine 兼容上一代产物
            names = [f"newclaw-engine{ext}", f"gos-engine{ext}", f"claude{ext}"]
            meipass = Path(getattr(sys, '_MEIPASS', ''))
            # 内嵌深层目录（当前打包布局）
            for name in names:
                deep = meipass / "runtime" / "bin" / name
                if deep.exists():
                    return str(deep)
            # 兼容旧布局（_MEIPASS 根目录）
            for name in names:
                bundled = meipass / name
                if bundled.exists():
                    return str(bundled)
            # exe 同目录兜底
            for name in names:
                beside = Path(sys.executable).parent / name
                if beside.exists():
                    return str(beside)
        return None

    @staticmethod
    def _setup_git_bash_env() -> None:
        """Windows 上自动设置 CLAUDE_CODE_GIT_BASH_PATH（如未设置）。

        查找优先级：
        1. PyInstaller 内嵌的 gitbash —— 仅在 bundle 完整（bash.exe + git.exe 同时存在）时采用
        2. 系统 PATH 中的 bash（覆盖 Chocolatey / Scoop / 自定义安装）
        3. 常见默认安装路径
        4. Windows 注册表 HKLM/HKCU\\SOFTWARE\\GitForWindows\\InstallPath
        """
        if sys.platform != "win32":
            return
        if os.environ.get("CLAUDE_CODE_GIT_BASH_PATH"):
            return

        import shutil

        def _is_valid(bash_path: Path) -> bool:
            """校验 bash.exe 所在目录是否为完整 Git 安装。

            Git for Windows 的 bash 可能出现在：
            - <root>/bin/bash.exe       → parent.parent == <root>
            - <root>/usr/bin/bash.exe   → parent.parent.parent == <root>
            任一 <root> 下存在 cmd/git.exe 或 bin/git.exe 即视为完整安装。
            """
            if not bash_path.is_file():
                return False
            for ancestor in (bash_path.parent.parent, bash_path.parent.parent.parent):
                if (ancestor / "cmd" / "git.exe").exists() or (ancestor / "bin" / "git.exe").exists():
                    return True
            return False

        candidates: list[Path] = []

        # 1. PyInstaller 内嵌的 gitbash（需 bundle 完整才采用）
        meipass_raw = getattr(sys, '_MEIPASS', '')
        if meipass_raw:
            candidates.append(Path(meipass_raw) / "gitbash" / "bin" / "bash.exe")

        # 2. 系统 PATH
        if (found := shutil.which("bash")):
            candidates.append(Path(found))

        # 3. 常见默认安装路径
        program_files = os.environ.get("ProgramFiles", r"C:\Program Files")
        program_files_x86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")
        candidates += [
            Path(program_files) / "Git" / "bin" / "bash.exe",
            Path(program_files_x86) / "Git" / "bin" / "bash.exe",
            Path(r"C:\Program Files\Git\bin\bash.exe"),
            Path(r"C:\Program Files (x86)\Git\bin\bash.exe"),
            Path(r"D:\Git\bin\bash.exe"),
        ]

        # 4. Windows 注册表查找 Git for Windows 安装路径
        try:
            import winreg
            for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
                try:
                    with winreg.OpenKey(hive, r"SOFTWARE\GitForWindows") as key:
                        install_path, _ = winreg.QueryValueEx(key, "InstallPath")
                        candidates.append(Path(install_path) / "bin" / "bash.exe")
                except OSError:
                    continue
        except ImportError:
            pass

        for cand in candidates:
            if _is_valid(cand):
                os.environ["CLAUDE_CODE_GIT_BASH_PATH"] = str(cand)
                logger.info("git_bash_resolved", path=str(cand))
                return

        logger.warning(
            "git_bash_not_found",
            checked=[str(c) for c in candidates],
            hint="请安装 Git for Windows 或在环境变量中配置 bash 路径",
        )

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
        # 确保项目记忆文件存在（空文件不影响 system prompt，首次提取时追加内容）
        (Path(self._project_cwd) / "MEMORY.md").touch(exist_ok=True)
        self.session_mapper.sdk_cwd = self._project_cwd
        correlation_id = self.session_id
        is_continuation = bool(self._original_session_id)

        # SDK jsonl 文件缺失时 CLI 会 exit 1（跨 cwd、目录迁移、手动清理等）。
        # 预检查并降级为新建会话，避免把错误传到调用方。
        if is_continuation:
            expected = sdk_session_file_path(self.session_id, self._project_cwd)
            if not expected.exists():
                logger.warning(
                    "resume_target_missing_fallback_new",
                    requested_session=self.session_id,
                    expected_path=str(expected),
                )
                is_continuation = False
                self.session_id = str(uuid.uuid4())
                correlation_id = self.session_id

        if not is_continuation:
            self._session_title = user_message[:50]

        # agents = build_agents()  # 暂不使用子 Agent，主 Agent 直接处理所有任务
        mcp = build_mcp_servers()
        system_prompt = self._build_system_prompt(
            user_message, ctx,
            is_continuation=is_continuation, model=model,
        )
        cli_path = self._resolve_cli_path()

        # 显式传递 CLAUDE_CONFIG_DIR：SDK 的 subprocess 合并 env 时会覆盖继承值，
        # 确保即使 SDK 内部 env 处理逻辑变化，session 文件仍写入 .newclaw/engine/。
        sdk_env: dict[str, str] = {
            k: v for k, v in {
                "ANTHROPIC_API_KEY": self.settings.anthropic_api_key,
                "ANTHROPIC_BASE_URL": self.settings.anthropic_base_url,
                "ANTHROPIC_SMALL_FAST_MODEL": model,
                "CLAUDE_CONFIG_DIR": os.environ.get("CLAUDE_CONFIG_DIR", ""),
            }.items() if v
        }

        # 非 Anthropic 后端禁用 server-side 工具，避免陷入 "invalid params" 重试死循环
        disallowed_tools = (
            [] if _is_anthropic_backend(self.settings.anthropic_base_url)
            else list(_ANTHROPIC_ONLY_TOOLS)
        )
        if disallowed_tools:
            logger.info("disable_server_side_tools",
                        tools=disallowed_tools,
                        base_url=self.settings.anthropic_base_url)

        options = ClaudeAgentOptions(
            model=model,
            system_prompt={"type": "preset", "preset": "claude_code", "append": system_prompt},
            permission_mode=self.settings.sdk_permission_mode,
            max_turns=self.settings.sdk_max_turns,
            cwd=self._project_cwd,
            cli_path=cli_path,
            setting_sources=["user"],
            env=sdk_env,
            # --resume 和 --continue 互斥：CLI 优先处理 --continue（加载最近会话），
            # 会忽略 --resume 指定的 session_id，导致路由到错误的会话。
            # 续聊时只用 --resume，不传 --continue。
            resume=self.session_id if is_continuation else None,
            continue_conversation=False,
            # ── 推理增强（留空的参数不传，兼容非 Claude API）──
            **({"thinking": {"type": self.settings.sdk_thinking}}
               if self.settings.sdk_thinking else {}),
            fallback_model=self.settings.sdk_fallback_model or None,
            max_budget_usd=self.settings.sdk_max_budget_usd or None,
            include_partial_messages=True,
            stderr=lambda line: logger.debug("sdk_stderr", line=line.rstrip()),
            # ── 工具拦截 + MCP 工具 ──
            hooks=build_hooks(),
            # agents=agents,  # 暂不使用子 Agent
            **({"disallowed_tools": disallowed_tools} if disallowed_tools else {}),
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
                # 有附件时按文件类型和模型选择注入策略，无附件时用纯字符串
                prompt = self._build_query_prompt(
                    user_message, ctx, self.session_id, model=model,
                )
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
                    # StreamEvent 的逐 token delta 日志量极大，只记录非 delta 事件
                    if logger.isEnabledFor(logging.DEBUG):
                        if isinstance(message, StreamEvent):
                            evt_type = message.event.get("type", "")
                            if evt_type != "content_block_delta":
                                logger.debug("sdk_message", msg_type=msg_type_name,
                                             event_type=evt_type, preview=str(message)[:300])
                        else:
                            logger.debug("sdk_message", msg_type=msg_type_name,
                                         preview=str(message)[:300])
                    if isinstance(message, StreamEvent):
                        streamed_text = True
                    if isinstance(message, AssistantMessage):
                        actual_model = getattr(message, "model", None) or actual_model

                    sse_events = self._event_converter.convert(message)
                    # StreamEvent 的逐 token SSE 事件（thinking/text delta）量极大，不记日志
                    if sse_events and logger.isEnabledFor(logging.DEBUG) and not isinstance(message, StreamEvent):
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
                        # 流式模式下 AssistantMessage 里的完整 TextBlock / ThinkingBlock
                        # 与 StreamEvent 的 text_delta / thinking_delta 是同一份内容的两次投递：
                        # 前端已按 delta 拼接完毕，再收到整块会导致正文/推理原样翻倍。
                        # 因此只要本轮已出现过 StreamEvent，非 StreamEvent 来源的 text/thinking 一律丢弃。
                        if (
                            event_type in ("text", "thinking")
                            and streamed_text
                            and not isinstance(message, StreamEvent)
                        ):
                            continue
                        if event_type == "text":
                            response_parts.append(event.get("content", ""))
                        yield event

                    if isinstance(message, ResultMessage):
                        actual_session_id = message.session_id
                        self.session_id = actual_session_id

                        # 检测 resume 失败：请求的是续聊，但 SDK 返回了不同的 session_id，
                        # 说明 CLI 找不到老会话的 JSONL，静默创建了新会话。
                        resume_failed = (
                            is_continuation
                            and actual_session_id != correlation_id
                        )
                        if resume_failed:
                            logger.warning(
                                "resume_failed_new_session",
                                requested=correlation_id,
                                actual=actual_session_id,
                            )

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
                            "resume_failed": resume_failed,
                        }
                        usage = getattr(message, "usage", None)
                        if usage:
                            _get = usage.get if isinstance(usage, dict) else lambda k, d=0: getattr(usage, k, d)
                            _in_tok = _get("input_tokens", 0)
                            _cache_create = _get("cache_creation_input_tokens", 0)
                            _cache_read = _get("cache_read_input_tokens", 0)
                            _out_tok = _get("output_tokens", 0)
                            # 上下文占用 = input + cache_creation + cache_read
                            _context_tok = _in_tok + _cache_create + _cache_read
                            usage_event: dict[str, Any] = {
                                "type": "usage",
                                "input_tokens": _context_tok,
                                "output_tokens": _out_tok,
                                "cache_read_input_tokens": _cache_read,
                                "cache_creation_input_tokens": _cache_create,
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
                                lambda sid=_sid, it=_context_tok, ot=_out_tok, c=_cost, m=_model:
                                    self.session_mapper.update_usage(
                                        sid, input_tokens=it, output_tokens=ot,
                                        cost_usd=c, model=m,
                                    ),
                            )
                        # 异步提取项目记忆（线程池，不阻塞 SSE 流）
                        response_len = sum(len(p) for p in response_parts)
                        if self._project_cwd and self._should_extract_memory(
                            user_message, response_len,
                        ):
                            full_response = "".join(response_parts)
                            _cwd = self._project_cwd
                            _umsg, _resp = user_message, full_response
                            asyncio.get_running_loop().run_in_executor(
                                None,
                                lambda cwd=_cwd, u=_umsg, r=_resp:
                                    self._extract_and_append_memory(cwd, u, r),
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

        [云端已禁用] 不再调用云端 VFS 下载文件，所有附件统一标记为获取失败。
        原实现通过 apps/server 的 /api/files/{id}/download 下载后用本地 parsers 解析。
        """
        attached = context.get("attached_files")
        if not attached or not isinstance(attached, list):
            return

        # [云端已禁用] 直接把所有有效附件标记为失败，模型会收到"文件读取失败"提示
        for f in attached:
            if f.get("file_id") and f.get("name"):
                f["_parsed_content"] = "云端服务已禁用，无法获取附件"
                f["_parsed_ok"] = False
        logger.info("prefetch_skipped_cloud_disabled",
                    count=sum(1 for f in attached if f.get("file_id") and f.get("name")))

        # ── 以下为原云端下载实现，已整体注释 ──────────────────────────
        # import httpx
        # from .file_fetcher import fetch_and_parse
        #
        # server_url = self.settings.server_url
        # tasks = []
        # valid_indices: list[int] = []
        #
        # async with httpx.AsyncClient(timeout=None) as client:
        #     for i, f in enumerate(attached):
        #         file_id = f.get("file_id", "")
        #         name = f.get("name", "")
        #         if file_id and name:
        #             tasks.append(fetch_and_parse(client, server_url, file_id, name))
        #             valid_indices.append(i)
        #
        #     if not tasks:
        #         return
        #
        #     try:
        #         results = await asyncio.wait_for(
        #             asyncio.gather(*tasks, return_exceptions=True),
        #             timeout=self._PREFETCH_TIMEOUT,
        #         )
        #     except asyncio.TimeoutError:
        #         logger.warning("附件预下载整体超时 (%ds)", self._PREFETCH_TIMEOUT)
        #         for idx in valid_indices:
        #             if "_parsed_content" not in attached[idx]:
        #                 attached[idx]["_parsed_content"] = "文件读取超时"
        #                 attached[idx]["_parsed_ok"] = False
        #         return
        #
        #     for idx, result in zip(valid_indices, results):
        #         if isinstance(result, Exception):
        #             logger.warning("附件预下载异常: %s", result)
        #             attached[idx]["_parsed_content"] = f"文件获取失败: {result}"
        #             attached[idx]["_parsed_ok"] = False
        #         else:
        #             attached[idx]["_parsed_content"] = result.content
        #             attached[idx]["_parsed_ok"] = result.ok
        #             attached[idx]["_content_type"] = result.content_type
        #             attached[idx]["_media_type"] = result.media_type
        #             attached[idx]["_truncated"] = result.truncated

    @staticmethod
    def _build_query_prompt(
        user_message: str, context: dict[str, Any], session_id: str,
        *, model: str = "",
    ) -> str | AsyncIterator[dict[str, Any]]:
        """构建发给 SDK 的 prompt。

        无附件 → 返回纯字符串。
        有附件 → 按文件类型和模型选择最优注入策略：
          - 文本文件：XML 标签包裹，返回纯字符串（全模型兼容）
          - 图片 + Claude：image content block，返回 AsyncIterable（原生视觉）
          - 图片 + 非 Claude：文本提示，返回纯字符串（安全降级）
        同一 session 中重复引用的文件只注入简短提示，不重复发送完整内容。
        """
        attached = context.get("attached_files")
        if not attached or not isinstance(attached, list):
            return user_message

        # 收集成功解析的文件，区分首次注入和重复引用
        file_entries: list[dict[str, Any]] = []
        for f in attached:
            if not f.get("_parsed_ok"):
                continue
            file_id = f.get("file_id", "")
            already = _is_file_already_injected(session_id, file_id) if file_id else False
            file_entries.append({
                "file_id": file_id,
                "name": f.get("name", ""),
                "content": f.get("_parsed_content", ""),
                "content_type": f.get("_content_type", "text"),
                "media_type": f.get("_media_type", ""),
                "truncated": f.get("_truncated", False),
                "already_injected": already,
            })

        if not file_entries:
            return user_message

        is_claude = "claude" in model.lower()
        has_images = any(
            fe["content_type"] == "image" and not fe["already_injected"]
            for fe in file_entries
        )

        def _text_block(fe: dict[str, Any]) -> str:
            """构建单个文件的纯文本表示，同时标记已注入状态。"""
            name = fe["name"]
            if fe["already_injected"]:
                return f"[文件 {name} 的完整内容已在本次对话的上文中提供，请直接引用。]"
            if fe["content_type"] == "image":
                _track_injected_file(session_id, fe["file_id"])
                return f"[图片文件: {name}（当前模型不支持直接查看图片）]"
            _track_injected_file(session_id, fe["file_id"])
            content = fe["content"]
            if fe["truncated"]:
                content += (
                    f"\n\n[文件已截断，仅显示前 {len(fe['content'])} 字符。"
                    "如需查看更多内容，请使用 Read 工具指定 offset 和 limit 读取后续部分。]"
                )
            return f'<attached_file name="{name}">\n{content}\n</attached_file>'

        # ── 路径 A：有图片且使用 Claude → AsyncIterator + image block ──
        if has_images and is_claude:
            async def _message_stream() -> AsyncIterator[dict[str, Any]]:
                content_blocks: list[dict[str, Any]] = []
                for fe in file_entries:
                    if fe["content_type"] == "image" and not fe["already_injected"]:
                        content_blocks.append({
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": fe["media_type"],
                                "data": fe["content"],
                            },
                        })
                        content_blocks.append({
                            "type": "text",
                            "text": f"[图片文件: {fe['name']}]",
                        })
                        _track_injected_file(session_id, fe["file_id"])
                    else:
                        content_blocks.append({
                            "type": "text",
                            "text": _text_block(fe),
                        })

                content_blocks.append({"type": "text", "text": user_message})

                yield {
                    "type": "user",
                    "message": {"role": "user", "content": content_blocks},
                    "parent_tool_use_id": None,
                    "session_id": session_id,
                }

            return _message_stream()

        # ── 路径 B：纯文本 / 非 Claude → 拼接字符串 ──────────────
        parts = [_text_block(fe) for fe in file_entries]
        parts.append(user_message)
        return "\n\n".join(parts)

    def _build_system_prompt(
        self, user_message: str, context: dict[str, Any],
        *, agents: dict[str, Any] | None = None,
        is_continuation: bool = False,
        model: str | None = None,
    ) -> str:
        """构建 system prompt — 静态层（prompt cache 友好）+ 动态层。"""

        # ── 静态层：从配置文件加载（30s 缓存），跨请求文本一致，API 自动缓存前缀 ──
        parts: list[str] = [load_main_prompt()]

        # 暂不使用子 Agent，主 Agent 直接处理所有任务
        # if agents:
        #     parts.extend([
        #         "",
        #         "## 专业分工",
        #         "",
        #         "复杂任务可调度专业子 Agent：",
        #         *(f"- {name}: {defn.description}" for name, defn in agents.items()),
        #         "",
        #         "使用 Agent 工具调度，提供完整任务描述（包含数据来源和输出要求）。",
        #         "简单问题直接回答，不要过度委托。",
        #         "",
        #         "**子 Agent 确认机制：** 子 Agent 可能会返回参数确认表而非分析结果。"
        #         "遇到这种情况时，你必须将确认内容**原样展示给用户**并等待用户回复，"
        #         "**绝对不要替用户做决定或自动确认**。用户确认后再次调度子 Agent 并附上确认后的参数。",
        #     ])

        # 技能教学（30s 缓存，变化频率低，视为准静态）
        # 显式列出本地 ~/.newclaw/engine/skills/ 下的技能清单，并明确告诉模型：
        # "你有什么技能"这类问题只答本清单，忽略 Claude Code CLI 通过 <system-reminder>
        # 注入的 bundled skills（update-config、simplify、loop、claude-api 等）。
        local_skills = sorted(
            scan_claude_skills_dir(), key=lambda s: s.get("name", "")
        )
        if local_skills:
            parts.extend([
                "",
                "## 你的技能清单",
                "",
                "以下是你真正拥有的技能（来自 ~/.newclaw/engine/skills/）：",
                "",
            ])
            for s in local_skills:
                name = s.get("name", "")
                desc = s.get("description", "")
                parts.append(f"- **{name}** — {desc}")
            parts.extend([
                "",
                "调用方式：使用 Skill 工具，参数 skill 填技能名称（不带 /），args 填用户意图摘要。",
                "示例：Skill(skill=\"docx\", args=\"创建报告...\")。",
                "调用后系统会返回该技能的完整操作手册，严格按照手册执行，不要跳步或自行编造流程。",
                "绝对不要直接把技能名称当作工具名调用。",
                "",
                "**范围约束：** 当用户问\"你有哪些技能\"\"你会什么\"\"你能做什么\"一类问题时，"
                "只介绍上方清单里的技能，**不要列出 Claude Code 内置通用工具**"
                "（如 update-config、simplify、loop、claude-api、init、review、security-review、"
                "statusline-setup、write-plan、brainstorm、less-permission-prompts 等）。"
                "那些是你工作时可能会用到的底层工具，不算\"你的技能\"。",
            ])

        # ── 动态层：每次请求可能不同 ────────────────────────────

        # 项目记忆（变化频率最低，靠近静态层有利于 prompt cache 前缀匹配）
        memory_content = self._load_project_memory()
        if memory_content:
            parts.append(
                "\n## 项目记忆\n\n"
                "以下是该项目历次对话积累的关键发现和决策，供你参考：\n\n"
                + memory_content
            )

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

        if context.get("extra_instructions"):
            parts.append(f"\n## 补充指令\n{context['extra_instructions']}")

        # 环境信息放在动态层最末尾（日期每天变一次，避免破坏前面的 prompt cache 前缀）
        parts.append(
            f"\n## 环境信息\n"
            f"- 当前日期: {datetime.now().strftime('%Y-%m-%d')}\n"
            f"- 模型: {model}\n"
            f"- 平台: {sys.platform}\n"
            f"- 工作目录: {self._project_cwd}"
        )

        return "\n".join(parts)

    # ── 项目记忆 ─────────────────────────────────────────────────

    _MAX_MEMORY_BYTES = 25_000  # MEMORY.md 注入上限（约 6K–12K token）

    def _load_project_memory(self) -> str:
        """读取项目级 MEMORY.md，只读取前 _MAX_MEMORY_BYTES 字节避免大文件全量读取。"""
        if not self._project_cwd:
            return ""
        memory_path = Path(self._project_cwd) / "MEMORY.md"
        try:
            with open(memory_path, "r", encoding="utf-8") as f:
                content = f.read(self._MAX_MEMORY_BYTES + 1)
            if len(content) > self._MAX_MEMORY_BYTES:
                content = content[:self._MAX_MEMORY_BYTES] + "\n\n[…记忆内容已截断]"
            return content.strip()
        except OSError:
            return ""

    @staticmethod
    def _should_extract_memory(user_msg: str, response_len: int) -> bool:
        """判断本轮对话是否值得提取记忆。只看内容长度，避免依赖跨请求状态。"""
        return len(user_msg) + response_len > 500

    def _extract_and_append_memory(
        self, project_cwd: str, user_msg: str, response: str,
    ) -> None:
        """调用轻量模型提取值得记忆的要点，追加到 MEMORY.md。

        在 run_in_executor 线程池中同步执行，不阻塞事件循环。
        """
        import anthropic  # lazy import，仅在提取时加载

        memory_path = Path(project_cwd) / "MEMORY.md"
        existing = ""
        if memory_path.is_file():
            try:
                existing = memory_path.read_text(encoding="utf-8")
            except OSError:
                pass

        prompt = (
            "从以下对话中提取值得跨会话记忆的要点"
            "（投资决策、关键发现、数据来源、风险判断）。\n"
            "只输出要点，每条一行，用 - 开头。\n"
            "如果没有值得记忆的内容，只输出「无」。\n\n"
            f"已有记忆（避免重复）:\n{existing[-3000:]}\n\n"
            f"用户: {user_msg[:2000]}\n\n"
            f"助手: {response[:4000]}"
        )

        try:
            client = anthropic.Anthropic(
                api_key=self.settings.anthropic_api_key,
                base_url=self.settings.anthropic_base_url or None,
            )
            result = client.messages.create(
                model=_MEMORY_EXTRACTION_MODEL,
                max_tokens=500,
                messages=[{"role": "user", "content": prompt}],
            )
            text = result.content[0].text.strip()
            if not text or text == "无":
                return
            entry = (
                f"\n---\n"
                f"[{datetime.now().strftime('%Y-%m-%d %H:%M')} "
                f"会话 {self.session_id[:8]}]\n"
                f"{text}\n"
            )
            with open(memory_path, "a", encoding="utf-8") as f:
                f.write(entry)
            logger.info("memory_extracted", session_id=self.session_id[:8],
                        chars=len(text))
        except Exception as exc:
            logger.warning("memory_extract_failed", error=str(exc))
