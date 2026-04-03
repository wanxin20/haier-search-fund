"""AgentEngine — core reasoning entry point using Claude Agent SDK."""

from __future__ import annotations

import asyncio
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
    ResultMessage,
    StreamEvent,
)
from .client_pool import pool

from ..config import AppSettings, get_settings, get_project_data_dir, register_project_name
from ..engine.session import SessionMapper
from ..engine.events import message_to_sse_events
from ..errors import AgentError
from ..skills.loader import scan_claude_skills_dir
from ..utils.logger import get_logger

logger = get_logger(__name__)


# Project stages from shared/schemas/project_stages.json — hardcoded for portability
_PROJECT_STAGES: dict[str, dict[str, str]] = {
    "research": {"label": "立项调研", "desc": "项目初始阶段，收集行业信息、识别潜在标的"},
    "screening": {"label": "初筛通过", "desc": "通过初步筛选标准，进入候选池"},
    "due_diligence": {"label": "深度尽调", "desc": "深入调研目标公司，包括财务、法律、业务尽调"},
    "investment_review": {"label": "投决会审", "desc": "提交投资决策委员会审议"},
    "signing": {"label": "签约交割", "desc": "签订投资协议、完成资金交割"},
    "post_investment": {"label": "投后管理", "desc": "投资完成后的持续管理、增值服务与退出规划"},
}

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

        # 确定项目工作目录并创建（此时 .index.json 已有映射，目录以项目名命名）
        self._project_cwd = str(get_project_data_dir(self.project_id, create=True))
        self.session_mapper.sdk_cwd = self._project_cwd
        correlation_id = self.session_id
        is_continuation = bool(self._original_session_id)
        if not is_continuation:
            self._session_title = user_message[:50]

        system_prompt = self._build_system_prompt(
            user_message, context or {}, is_continuation=is_continuation,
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
                await client.query(user_message, session_id=self.session_id)

                response_parts: list[str] = []
                # 跟踪是否已通过 StreamEvent 流式输出了文本，
                # 若是则跳过 AssistantMessage 里的重复 text 事件
                streamed_text = False
                # 记录 SDK 实际使用的模型名（从 AssistantMessage.model 获取）
                actual_model: str | None = None

                async for message in client.receive_response():
                    msg_type_name = type(message).__name__
                    logger.debug(
                        "sdk_message",
                        msg_type=msg_type_name,
                        preview=str(message)[:300],
                    )
                    if isinstance(message, StreamEvent):
                        streamed_text = True
                    if isinstance(message, AssistantMessage):
                        actual_model = getattr(message, "model", None) or actual_model

                    sse_events = message_to_sse_events(message)
                    if sse_events:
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

    def _build_system_prompt(
        self, user_message: str, context: dict[str, Any],
        *, is_continuation: bool = False,
    ) -> str:
        """Build a system prompt with project context."""
        skill_lines = [
            f"- /{m['name']}: {m.get('description', '')}"
            for m in scan_claude_skills_dir()
        ]
        skills_section = (
            "\n--- 可用技能（必须通过 Skill 工具调用）---\n"
            "重要：调用技能时，必须使用 Skill 工具，参数 skill 填技能名称（不带 /）。\n"
            "示例：Skill(skill=\"docx\", args=\"创建报告...\")。\n"
            "绝对不要直接把技能名称当作工具名来调用。\n\n"
            "当你调用 Skill 工具后，系统会返回该技能的完整操作手册。\n"
            "你必须严格按照手册中的步骤和脚本来执行，不要自行编写替代方案。\n"
            "技能手册中提到的脚本文件位于手册开头标注的 Base directory 下。\n\n"
            + "\n".join(skill_lines)
            + "\n--- 结束 ---\n"
            if skill_lines else ""
        )

        parts: list[str] = [
            "你是 Haier Search Fund 的 AI 研究助手。",
            "你擅长帮助用户进行搜索基金研究、行业分析和尽职调查。",
            "始终使用中文回复，除非用户要求使用其他语言。",
            "",
            "--- 工作目录 ---",
            "你的当前工作目录是本项目的专属数据沙箱，按项目隔离。",
            "使用 Write 工具生成的文件（报告、表格、分析文档等）会自动保存在此目录下，用户可在「项目空间」面板中查看。",
            "请将产物文件直接写到当前目录或其子目录，不要使用绝对路径。",
            "此目录不包含技能文件——请勿用 Glob/Bash 搜索技能，直接参考下方列表。",
            "--- 结束 ---",
        ]
        if skills_section:
            parts.append(skills_section)

        # Project context
        project_name = context.get("project_name")
        project_stage = context.get("project_stage")
        project_industry = context.get("project_industry")
        if project_name or project_stage or project_industry:
            parts.append("\n--- 当前项目 ---")
            if project_name:
                parts.append(f"项目名称: {project_name}")
            if project_stage:
                stage_info = _PROJECT_STAGES.get(project_stage)
                if stage_info:
                    parts.append(f"阶段: {stage_info['label']} — {stage_info['desc']}")
                else:
                    parts.append(f"阶段: {project_stage}")
            if project_industry:
                parts.append(f"行业: {project_industry}")
            parts.append("--- 结束 ---\n")

        # 用户引用的附件（文件名 + 下载地址），模型可通过 WebFetch 获取内容
        attached = context.get("attached_files")
        if attached and isinstance(attached, list):
            parts.append("\n--- 用户引用的文件 ---")
            for f in attached:
                name = f.get("name", "")
                url = f.get("download_url", "")
                parts.append(f"- {name}  下载地址: {url}")
            parts.append("如需查看文件内容，请使用 WebFetch 工具访问上述下载地址获取。")
            parts.append("--- 结束 ---\n")

        if context.get("extra_instructions"):
            parts.append(context["extra_instructions"])

        return "\n".join(parts)
