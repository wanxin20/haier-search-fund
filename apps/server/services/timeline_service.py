"""技能工作流时间线服务 — 调用 LLM 从 Markdown content 提取结构化工作流步骤。

使用阿里云百炼 DeepSeek V3.2（OpenAI 兼容协议），配置存储在 system_config 表的
timeline_llm key 中。提供进程级缓存 + 失效机制，与 EmbeddingService 模式一致。
"""

from __future__ import annotations

import json
import logging
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.models.config import SystemConfig

logger = logging.getLogger(__name__)

# ── 进程级配置缓存 ──────────────────────────────────────────────

_config_cache: dict[str, Any] | None = None


async def load_timeline_llm_config(db: AsyncSession) -> dict[str, Any]:
    """从 system_config 表加载 timeline_llm 配置，带内存缓存。"""
    global _config_cache
    if _config_cache is not None:
        return _config_cache
    result = await db.execute(
        select(SystemConfig).where(SystemConfig.key == "timeline_llm")
    )
    cfg = result.scalar_one_or_none()
    if not cfg or not cfg.value:
        raise RuntimeError(
            "system_config 中缺少 'timeline_llm' 配置项，请先执行 004 迁移脚本"
        )
    _config_cache = cfg.value
    return _config_cache


def invalidate_timeline_llm_cache() -> None:
    """管理员更新配置后调用，清除缓存使下次请求重新从 DB 加载。"""
    global _config_cache
    _config_cache = None


# ── HTTP 客户端复用 ─────────────────────────────────────────────

_http_client: httpx.AsyncClient | None = None


def _get_http_client() -> httpx.AsyncClient:
    """获取可复用的 httpx 异步客户端。"""
    global _http_client
    if _http_client is None or _http_client.is_closed:
        _http_client = httpx.AsyncClient(timeout=60.0)
    return _http_client


# ── 提取 Prompt ────────────────────────────────────────────────

_SYSTEM_PROMPT: str = (
    "你是一个技能工作流分析专家。请从用户提供的 Markdown 格式技能内容中，"
    "提取出该技能的核心工作流步骤。\n\n"
    "要求：\n"
    "1. 提取 3-15 个关键步骤，每个步骤用简短的标题概括（不超过 30 字）\n"
    "2. 按执行顺序排列\n"
    "3. 只关注实际操作步骤，忽略说明性、背景性、注意事项等非操作文字\n"
    "4. 严格返回纯 JSON 数组格式，不要输出任何额外文字、解释或 markdown 标记\n"
    "5. 格式示例: [{\"step\":1,\"title\":\"解析用户需求\"},{\"step\":2,\"title\":\"构建数据模型\"}]\n"
)


# ── 核心提取函数 ────────────────────────────────────────────────


async def extract_timeline(
    db: AsyncSession,
    content: str,
) -> list[dict[str, Any]]:
    """调用 LLM 从技能 content 中提取工作流时间线。

    Args:
        db: 数据库会话，用于读取 LLM 配置
        content: 技能的 Markdown 内容（SKILL.md body）

    Returns:
        时间线步骤列表: [{"step": 1, "title": "..."}, ...]
        提取失败时返回空列表（不抛异常，避免阻塞主流程）
    """
    if not content or not content.strip():
        return []

    try:
        cfg = await load_timeline_llm_config(db)
    except RuntimeError:
        logger.warning("timeline_llm 配置未找到，跳过时间线提取")
        return []

    base_url: str = cfg["base_url"].rstrip("/")
    api_key: str = cfg["api_key"]
    model: str = cfg.get("model", "deepseek-v3.2")
    max_tokens: int = cfg.get("max_tokens", 2000)
    temperature: float = cfg.get("temperature", 0.3)

    # 截断过长内容，避免 token 超限（保留前 15000 字符，足以覆盖主要流程）
    truncated_content: str = content[:15000]

    payload: dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": truncated_content},
        ],
        "max_tokens": max_tokens,
        "temperature": temperature,
    }

    try:
        client = _get_http_client()
        resp = await client.post(
            f"{base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
        )
        if resp.status_code != 200:
            logger.error(
                "LLM 时间线提取请求失败: status=%s, body=%s",
                resp.status_code,
                resp.text[:500],
            )
            return []

        data: dict[str, Any] = resp.json()
        raw_text: str = data["choices"][0]["message"]["content"].strip()

        # LLM 可能用 ```json ... ``` 包裹返回结果，需要剥离
        if raw_text.startswith("```"):
            raw_text = "\n".join(
                line for line in raw_text.split("\n")
                if not line.strip().startswith("```")
            ).strip()

        timeline: list[dict[str, Any]] = json.loads(raw_text)

        # 校验格式并规范化
        result: list[dict[str, Any]] = []
        for i, item in enumerate(timeline):
            if not isinstance(item, dict) or "title" not in item:
                continue
            title: str = str(item["title"]).strip()
            if not title:
                continue
            # 截断过长标题
            if len(title) > 30:
                title = title[:30]
            result.append({"step": i + 1, "title": title})

        logger.info("时间线提取成功: %d 个步骤", len(result))
        return result

    except json.JSONDecodeError as e:
        logger.error("LLM 返回的时间线 JSON 解析失败: %s", e)
        return []
    except Exception as e:
        logger.error("时间线提取过程异常: %s", e)
        return []
