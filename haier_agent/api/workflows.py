"""工作流 — 对话提炼 + 指令重放。

核心范式：从一次真实对话中提炼用户的动作指令序列（"录制"），
后续可重放这些指令到新 session（"回放"）。

端点：
- POST /agent/sessions/{session_id}/extract-instructions
    读取会话历史 → LLM 提炼指令序列 → 返回 list[Instruction]
- POST /agent/workflows/replay
    接收指令列表 + 变量 → 新建 session → 逐条作为 user_message 发送
"""

from __future__ import annotations

import asyncio
import json
import re
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from . import error_response
from ..server.security import verify_local_token
from ..config import get_settings
from ..engine.agent import _ANTHROPIC_ONLY_TOOLS, _is_anthropic_backend
from ..engine.session import SessionMapper
from ..engine.workflow_runner import WorkflowRunner
from ..utils.content import blocks_to_text
from ..utils.logger import get_logger
from ..utils.streaming import sse_stream_with_heartbeat

logger = get_logger(__name__)

_EXTRACTION_MAX_MESSAGES = 200
_PER_MESSAGE_CHAR_CAP = 2000        # 单条消息截断，防止超长输出撑爆提炼 prompt
_TOTAL_CONVERSATION_CHAR_CAP = 200_000  # 整体对话截断
# 匹配 {{变量名}}，与前端 extractVariables 保持一致；支持中英文标识
_VARIABLE_PATTERN = re.compile(r"\{\{\s*([\w\u4e00-\u9fa5]+)\s*\}\}")


# ── Models ──

class Instruction(BaseModel):
    """提炼出的单条指令。"""
    id: str
    order: int
    content: str                          # 指令原文（可含 {{变量}}）
    note: str | None = None               # 备注（可选）
    requires_attachment: bool = False     # 是否需要附件（LLM 标注）


class WorkflowVariable(BaseModel):
    """提炼出的变量元信息 —— 支撑运行前填表。

    来源两类：
    1. 实体替换（公司、日期、行业等）
    2. 对话中的用户确认/决策（"用 2024 年数据"、"改柱状图"）
    """
    key: str
    question: str                         # 面向用户的提问文案
    default: str | None = None            # 原对话中的值，作为默认
    hint: str | None = None               # 可选说明


class ExtractResponse(BaseModel):
    session_id: str
    instructions: list[Instruction]
    variables: list[WorkflowVariable] = []


class ReplayRequest(BaseModel):
    """重放工作流请求。"""
    instructions: list[Instruction]       # 要执行的指令序列
    variables: dict[str, str] | None = None  # 变量填充（{{var}} → value）
    project_id: str = "default"
    user_id: str = ""
    model: str | None = None


# ── 提炼 Prompt ──

_EXTRACTION_SYSTEM_PROMPT = """你是一个对话分析师。分析下面的用户-助手对话，从中提炼"动作指令序列"，把这次对话固化成可重放的工作流。

=== 提炼规则 ===
1. 只提取用户发出的"动作指令"（要求 agent 做什么），忽略闲聊、确认、追问。
2. 将连续的微调/修正（"改成柱状图""用 2024 年数据重算"）合并到相关主指令里，形成完整意图。
3. 解析所有指代（"上面说的""刚才那个""第二个"），替换为具体实体。
4. 如果某条指令依赖附件（文件上传、图片等），在 requires_attachment 标为 true。
5. 按对话中出现的顺序输出。

=== 变量标识（内嵌在指令里，不单独列出） ===
指令中凡是"可以换成其他值的内容"，直接用 `{{变量名}}` 包在原句子里，不要抽出来单独成段。

哪些算变量：
- 实体类：研究/分析的对象（公司、行业、地区、标的、文件名等）
  例："分析光伏行业" → "分析 {{行业}}"
- 决策类：用户明确选择过的参数（时间、数值、图表类型、筛选条件等）
  例："用 2024 年数据画柱状图" → "用 {{数据年份}} 年数据画 {{图表类型}}"

变量命名规则：
- 中文或英文下划线均可，贴合语义（如 {{行业}}、{{data_year}}、{{公司列表}}）
- 同一概念在多条指令中用同一个变量名，保持一致
- 不要用纯数字、特殊符号或空格

=== 严格返回 JSON ===
不要 markdown 代码块，不要解释文字，只返回 instructions 数组（不再返回 variables）：
{
  "instructions": [
    {"content": "分析 {{行业}} 的市场规模", "requires_attachment": false},
    {"content": "对比 {{行业}} 头部公司，用 {{数据年份}} 年数据画 {{图表类型}}", "requires_attachment": false}
  ]
}

如果对话没有可提炼的动作指令，instructions 返回空数组 []。"""


def _messages_to_text(messages: list[dict[str, Any]]) -> str:
    """将会话消息格式化为纯文本，供 LLM 分析。

    对每条消息做长度截断（防止单条 assistant 输出上万字符撑爆 prompt），
    并在整体拼接后再做一次总长度保护。
    """
    lines: list[str] = []
    for msg in messages:
        role = msg.get("role", "")
        content = msg.get("content", "")
        if not role or not content:
            continue
        if len(content) > _PER_MESSAGE_CHAR_CAP:
            content = content[:_PER_MESSAGE_CHAR_CAP] + "…[截断]"
        lines.append(f"[{role}] {content}")
    joined = "\n\n".join(lines)
    if len(joined) > _TOTAL_CONVERSATION_CHAR_CAP:
        # 保留尾部（最近的对话更能反映最终意图）
        joined = "…[前文截断]\n\n" + joined[-_TOTAL_CONVERSATION_CHAR_CAP:]
    return joined


async def _extract_instructions_via_llm(
    conversation_text: str,
    model: str,
) -> list[dict[str, Any]]:
    """调用 LLM 从对话中提炼指令序列（变量内嵌在指令文本里，不单独输出）。

    返回 instructions 列表。
    """
    from claude_agent_sdk import ClaudeSDKClient
    from claude_agent_sdk.types import AssistantMessage, ClaudeAgentOptions, ResultMessage

    settings = get_settings()
    disallowed = (
        [] if _is_anthropic_backend(settings.anthropic_base_url)
        else list(_ANTHROPIC_ONLY_TOOLS)
    )
    options = ClaudeAgentOptions(
        model=model,
        system_prompt=_EXTRACTION_SYSTEM_PROMPT,
        permission_mode="bypassPermissions",
        max_turns=1,  # 单轮提炼，不走工具
        env={
            "ANTHROPIC_API_KEY": settings.anthropic_api_key,
            "ANTHROPIC_BASE_URL": settings.anthropic_base_url,
        },
        **({"disallowed_tools": disallowed} if disallowed else {}),
    )

    client = ClaudeSDKClient(options=options)
    await client.connect()
    try:
        await client.query(f"以下是对话历史，请提炼指令：\n\n{conversation_text}")
        response_text = ""
        async for msg in client.receive_response():
            if isinstance(msg, AssistantMessage):
                for block in msg.content:
                    if hasattr(block, "text"):
                        response_text += block.text
            if isinstance(msg, ResultMessage):
                break
    finally:
        await client.disconnect()

    # 解析 LLM 返回的 JSON
    response_text = response_text.strip()
    # 容错：去掉可能的 markdown 代码块包裹
    if response_text.startswith("```"):
        response_text = re.sub(r"^```(?:json)?\n", "", response_text)
        response_text = re.sub(r"\n```$", "", response_text)

    try:
        data = json.loads(response_text)
    except json.JSONDecodeError as exc:
        logger.error("extraction_json_parse_failed", response=response_text[:500], error=str(exc))
        raise ValueError(f"LLM 返回的 JSON 解析失败: {exc}")

    raw_instructions = data.get("instructions", [])
    if not isinstance(raw_instructions, list):
        raise ValueError("LLM 返回缺少 instructions 数组")
    return raw_instructions


def _derive_variables_from_instructions(
    instructions: list[Instruction],
) -> list[WorkflowVariable]:
    """扫描指令文本的 {{key}} 占位符，按首次出现顺序去重生成变量列表。

    question 回退为 key 本身，运行工作流时的表单以此作 label。
    """
    keys = dict.fromkeys(
        m.group(1)
        for ins in instructions
        for m in _VARIABLE_PATTERN.finditer(ins.content)
    )
    return [WorkflowVariable(key=key, question=key) for key in keys]


def _apply_variables(content: str, variables: dict[str, str] | None) -> str:
    """将 {{var}} 占位符替换为具体值。

    使用单次正则扫描而非循环 str.replace，避免值中包含 {{other}} 时被二次替换。
    未声明的变量保持原样。
    """
    if not variables:
        return content
    return _VARIABLE_PATTERN.sub(
        lambda m: variables.get(m.group(1), m.group(0)),
        content,
    )


# ── Router ──

def create_workflows_router() -> APIRouter:
    router = APIRouter()

    @router.post("/sessions/{session_id}/extract-instructions", response_model=ExtractResponse)
    async def extract_instructions(
        session_id: str,
        user_id: str = Query(""),
        _=Depends(verify_local_token),
    ):
        """从会话历史中提炼指令序列。"""
        settings = get_settings()
        mapper = SessionMapper(settings.db_path)

        if user_id:
            owner = mapper.get_session_owner(session_id)
            if owner is None:
                return error_response(404, "RESOURCE_NOT_FOUND", "会话不存在")
            if owner and owner != user_id:
                return error_response(403, "FORBIDDEN", "无权操作此会话")

        try:
            raw_messages = await asyncio.to_thread(
                mapper.get_session_history, session_id, _EXTRACTION_MAX_MESSAGES,
            )
        except Exception as exc:
            logger.error("session_history_read_failed", session_id=session_id, error=str(exc))
            return error_response(500, "INTERNAL_ERROR", f"读取会话历史失败: {exc}")

        simple_messages: list[dict[str, Any]] = []
        for msg in raw_messages:
            api_msg = getattr(msg, "message", None)
            if api_msg is None:
                continue
            if isinstance(api_msg, dict):
                role = api_msg.get("role", "")
                raw_content = api_msg.get("content", "")
            else:
                role = getattr(api_msg, "role", "")
                raw_content = getattr(api_msg, "content", "")
            if not role:
                continue
            content_str = blocks_to_text(raw_content)
            if content_str:
                simple_messages.append({"role": role, "content": content_str})

        if not simple_messages:
            return error_response(400, "EMPTY_SESSION", "会话暂无可提炼内容")

        conversation_text = _messages_to_text(simple_messages)
        try:
            raw_instructions = await _extract_instructions_via_llm(
                conversation_text, settings.default_model,
            )
        except Exception as exc:
            logger.error("extraction_failed", session_id=session_id, error=str(exc))
            return error_response(500, "EXTRACTION_FAILED", f"提炼失败: {exc}")

        instructions = [
            Instruction(
                id=str(uuid.uuid4()),
                order=i,
                content=str(item.get("content", "")).strip(),
                requires_attachment=bool(item.get("requires_attachment", False)),
            )
            for i, item in enumerate(raw_instructions)
            if isinstance(item, dict) and item.get("content")
        ]

        variables = _derive_variables_from_instructions(instructions)

        return ExtractResponse(
            session_id=session_id,
            instructions=instructions,
            variables=variables,
        )

    @router.post("/workflows/replay")
    async def replay_workflow(
        body: ReplayRequest,
        _=Depends(verify_local_token),
    ):
        """重放工作流：新建 session，逐条指令作为 user_message 发送。"""
        if not body.instructions:
            return error_response(400, "EMPTY_INSTRUCTIONS", "指令列表为空")

        # 变量替换
        resolved = [
            {
                "id": ins.id,
                "order": ins.order,
                "content": _apply_variables(ins.content, body.variables),
            }
            for ins in body.instructions
        ]

        runner = WorkflowRunner(
            instructions=resolved,
            project_id=body.project_id,
            user_id=body.user_id,
            model=body.model,
        )

        return StreamingResponse(
            sse_stream_with_heartbeat(runner.run(), error_code="REPLAY_ERROR"),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Execution-Id": runner.execution_id,
            },
        )

    return router
