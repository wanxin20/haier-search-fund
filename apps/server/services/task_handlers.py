"""异步任务 Handler 注册 — 所有任务类型的处理函数集中定义。

新增任务类型只需：
1. 在 enums.py 的 AsyncTaskType 中添加常量
2. 在此文件中实现 handler 函数
3. 在 register_all_handlers() 中注册

Handler 约定：
- handler 接收独立 session，框架负责 commit，handler 内部无需手动 commit
- handler 应尽量保证幂等性，因为超时/崩溃可能导致重复执行
- 返回 dict 作为执行结果记录到 async_tasks.result，或 None
"""

from __future__ import annotations

import logging
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.models.enums import AsyncTaskType
from apps.server.services.task_queue import register_handler

logger = logging.getLogger(__name__)


# ── 时间线生成 Handler ────────────────────────────────────────


async def handle_timeline_generate(
    db: AsyncSession,
    payload: dict[str, Any],
) -> dict[str, Any] | None:
    """从技能 content 调用 LLM 提取工作流时间线并写入数据库。

    payload 结构:
        skill_id: str       — 技能 UUID
        content: str        — SKILL.md 的 Markdown 内容
        dispatched_at: str  — 任务创建时的时间戳（ISO），用于防竞态
    """
    from apps.server.services.skill_service import SkillService
    from apps.server.services.timeline_service import extract_timeline

    skill_id = UUID(payload["skill_id"])
    content = payload["content"]
    dispatched_at = payload.get("dispatched_at", "")

    timeline = await extract_timeline(db, content)
    if not timeline:
        return {"skipped": True, "reason": "LLM 未返回有效时间线"}

    skill = await SkillService.get_skill(db, skill_id)
    # 防竞态：若技能在后台执行期间被更新过，放弃写入
    if skill.updated_at and dispatched_at and skill.updated_at.isoformat() > dispatched_at:
        logger.info("时间线生成跳过: skill_id=%s（技能已被更新）", skill_id)
        return {"skipped": True, "reason": "技能已被更新，放弃覆盖"}

    skill.workflow_timeline = timeline
    return {"steps": len(timeline)}


# ── 文件索引 Handler ──────────────────────────────────────────


async def handle_file_index(
    db: AsyncSession,
    payload: dict[str, Any],
) -> dict[str, Any] | None:
    """索引文件到知识库（解析 → embedding → pgvector）。

    payload 结构:
        file_id: str     — 文件 UUID
        project_id: str  — 项目 UUID
        user_id: str     — 操作用户 UUID
    """
    from apps.server.services.knowledge_service import KnowledgeService

    chunk_count = await KnowledgeService.index_file(
        db,
        UUID(payload["file_id"]),
        UUID(payload["project_id"]),
        UUID(payload["user_id"]),
    )
    return {"chunks": chunk_count}


# ── 注册入口 ──────────────────────────────────────────────────


def register_all_handlers() -> None:
    """注册所有任务 handler。在 Worker 启动前调用。"""
    register_handler(AsyncTaskType.TIMELINE_GENERATE, handle_timeline_generate)
    register_handler(AsyncTaskType.FILE_INDEX, handle_file_index)
