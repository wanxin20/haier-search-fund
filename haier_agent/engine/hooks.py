"""Agent hooks — 工具调用拦截与增强。

通过 SDK 的 hooks 机制在工具调用前后注入逻辑，
完全基于公开 API（HookMatcher + HookCallback）。

功能：
- PreToolUse: 审计日志 + 沙箱路径守卫 + 危险命令拦截（defense-in-depth）
- PostToolUse: 工具耗时记录 + 搜索结果不足时注入策略提示
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from claude_agent_sdk.types import HookContext, HookInput, HookJSONOutput, HookMatcher

from ..utils.logger import get_logger
from ..utils.path import PathTraversalError, safe_resolve

logger = get_logger(__name__)

# pre/post 配对追踪工具调用耗时，用于性能日志。
# 进程级状态；UUID 键几乎不会跨会话碰撞，泄漏条目仅影响日志精度。
_call_start: dict[str, float] = {}

# 搜索结果低于此字符数视为"结果不足"，触发策略提示
_SEARCH_RESULT_MIN_LEN = 100

# _call_start 容量上限，防止长期运行进程中被中断的调用残留累积
_CALL_START_MAX_SIZE = 500


def _deny(reason: str) -> HookJSONOutput:
    """构造 PreToolUse 拒绝响应。"""
    return {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": reason,
        }
    }


# ── PreToolUse ───────────────────────────────────────────────────


async def pre_tool_audit(
    hook_input: HookInput,
    tool_use_id: str | None,
    context: HookContext,
) -> HookJSONOutput:
    """工具调用前：审计日志 + 安全校验。"""
    tool_name = hook_input.get("tool_name", "")
    tool_input = hook_input.get("tool_input", {})

    if tool_use_id:
        # 清理过期条目，防止中断的调用残留累积
        if len(_call_start) > _CALL_START_MAX_SIZE:
            cutoff = time.monotonic() - 300
            stale = [k for k, v in _call_start.items() if v < cutoff]
            for k in stale:
                del _call_start[k]
        _call_start[tool_use_id] = time.monotonic()

    logger.info("tool_pre", tool=tool_name, call_id=tool_use_id)

    # ── 沙箱路径守卫：Write/Edit 只允许写入 cwd 内 ──
    if tool_name in ("Write", "Edit", "MultiEdit"):
        file_path = tool_input.get("file_path", "")
        cwd = hook_input.get("cwd", "")
        if file_path and cwd:
            try:
                safe_resolve(Path(cwd), file_path)
            except (PathTraversalError, ValueError, OSError):
                return _deny("只允许写入项目沙箱目录内")

    # ── Bash 危险命令拦截（defense-in-depth，非唯一防线）──
    # SDK 的 permission_mode 是主安全边界；此处仅兜底拦截最危险的破坏性命令。
    # 子字符串匹配可被绕过（如拆分 flag、编码），不作为安全保证。
    if tool_name == "Bash":
        command = tool_input.get("command", "")
        for pattern in ("rm -rf /", "mkfs", "format c:", "del /s /q c:"):
            if pattern in command.lower():
                return _deny(f"禁止执行危险命令: {pattern}")

    return {}


# ── PostToolUse ──────────────────────────────────────────────────


async def post_tool_context(
    hook_input: HookInput,
    tool_use_id: str | None,
    context: HookContext,
) -> HookJSONOutput:
    """工具调用后：耗时记录 + 搜索结果不足时注入提示。"""
    tool_name = hook_input.get("tool_name", "")

    if tool_use_id and tool_use_id in _call_start:
        elapsed_ms = int((time.monotonic() - _call_start.pop(tool_use_id)) * 1000)
        logger.info("tool_post", tool=tool_name, call_id=tool_use_id,
                     duration_ms=elapsed_ms)

    # ── 搜索/检索结果不足时引导模型换策略 ──
    tool_response = hook_input.get("tool_response", "")
    if tool_name in ("WebSearch", "Grep") or (
        tool_name.startswith("mcp__") and "search" in tool_name.lower()
    ):
        response_str = str(tool_response) if tool_response else ""
        if len(response_str) < _SEARCH_RESULT_MIN_LEN:
            return {
                "hookSpecificOutput": {
                    "hookEventName": "PostToolUse",
                    "additionalContext": (
                        "搜索结果较少。建议：1) 尝试更宽泛或不同角度的关键词 "
                        "2) 如果是专业术语，尝试同义词 "
                        "3) 明确告知用户当前可获取的信息有限"
                    ),
                }
            }

    return {}


# ── 构建 hooks 配置 ──────────────────────────────────────────────


def build_hooks() -> dict[str, list[HookMatcher]]:
    """构建 SDK hooks 配置，传入 ClaudeAgentOptions.hooks。"""
    return {
        "PreToolUse": [
            HookMatcher(matcher=None, hooks=[pre_tool_audit], timeout=5.0),
        ],
        "PostToolUse": [
            HookMatcher(matcher=None, hooks=[post_tool_context], timeout=10.0),
        ],
    }
