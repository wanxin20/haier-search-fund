"""Synchronize memory to the cloud server + offline queue.

Facts format aligned with shared/schemas/memory_sync.schema.json:
  facts: [{entity: str, fact: str, confidence: float}, ...]
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from ..sync.cloud_client import CloudClient
from ..sync.queue import SyncQueue
from ..config import AppSettings
from ..utils.logger import get_logger

logger = get_logger(__name__)

# LLM prompt to extract structured entity-fact pairs (matches memory_sync.schema.json)
EXTRACT_PROMPT = (
    "从以下对话中提取关键事实，返回 JSON 格式：\n"
    '{"summary": "一句话摘要", "facts": [\n'
    '  {"entity": "实体名称", "fact": "关于该实体的事实", "confidence": 0.9},\n'
    '  ...\n'
    "]}\n"
    "实体可以是公司名、人名、项目名、行业名等。\n"
    "只返回 JSON，不要其他内容。\n\n对话：\n"
)


class MemorySyncClient:
    """Push local memory changes to the server, with offline queue fallback."""

    def __init__(self, settings: AppSettings, anthropic_client=None):
        self.cloud = CloudClient(settings)
        self.queue = SyncQueue(settings.db_path)
        self.llm = anthropic_client

    async def push_facts(
        self,
        project_id: str,
        summary: str,
        facts: list[dict[str, Any]],
        conversation_id: str | None = None,
    ) -> bool:
        """Push structured facts to the server.

        Args:
            project_id: Project UUID
            summary: One-line conversation summary
            facts: List of {entity, fact, confidence} dicts
            conversation_id: Optional conversation UUID for tracing
        """
        idempotency_key = str(uuid.uuid4())
        payload = {
            "project_id": project_id,
            "summary": summary,
            "facts": facts,
        }
        if conversation_id:
            payload["conversation_id"] = conversation_id

        try:
            await self.cloud.post(
                "/api/memory/sync",
                payload,
                headers={"X-Idempotency-Key": idempotency_key},
            )
            logger.info("memory_synced", project_id=project_id, count=len(facts))
            return True
        except Exception as exc:
            logger.warning(
                "memory_sync_failed_queued",
                project_id=project_id,
                error=str(exc),
            )
            self.queue.enqueue(
                action="push_memory",
                payload=json.dumps(payload, ensure_ascii=False),
                idempotency_key=idempotency_key,
            )
            return False

    async def extract_and_push(
        self, project_id: str, messages: list[dict[str, Any]]
    ) -> None:
        """Extract entity-fact pairs from recent messages via LLM and push them.

        Uses the structured format defined in memory_sync.schema.json:
          facts: [{entity, fact, confidence}, ...]
        """
        if not messages or not self.llm:
            return

        conversation = "\n".join(
            f"[{m['role']}] {m['content'][:500]}"
            for m in messages[-10:]
            if isinstance(m.get("content"), str)
        )
        if not conversation:
            return

        try:
            resp = await self.llm.messages.create(
                model="claude-haiku-4-20250514",
                max_tokens=500,
                messages=[
                    {"role": "user", "content": EXTRACT_PROMPT + conversation}
                ],
            )
            parsed = json.loads(resp.content[0].text)
            summary = parsed.get("summary", "")
            facts = parsed.get("facts", [])

            # Validate fact structure
            valid_facts = []
            for f in facts:
                if isinstance(f, dict) and "entity" in f and "fact" in f:
                    valid_facts.append({
                        "entity": str(f["entity"])[:200],
                        "fact": str(f["fact"])[:2000],
                        "confidence": float(f.get("confidence", 0.8)),
                    })

            if valid_facts:
                await self.push_facts(project_id, summary, valid_facts)

        except Exception as e:
            logger.warning(
                "memory_extract_failed", project_id=project_id, error=str(e)
            )

    async def flush_queue(self) -> int:
        """Process pending items in the offline queue. Returns count of flushed items."""
        pending = self.queue.get_pending()
        flushed = 0
        for item in pending:
            try:
                payload = (
                    json.loads(item["payload"])
                    if isinstance(item["payload"], str)
                    else item["payload"]
                )
                await self.cloud.post(
                    "/api/memory/sync",
                    payload,
                    headers={
                        "X-Idempotency-Key": item.get(
                            "idempotency_key", str(uuid.uuid4())
                        )
                    },
                )
                self.queue.mark_done(item["id"])
                flushed += 1
            except Exception as exc:
                self.queue.mark_retry(item["id"])
                logger.warning(
                    "queue_flush_retry", id=item["id"], error=str(exc)
                )
        return flushed

    async def close(self):
        """Close the underlying HTTP client."""
        await self.cloud.close()
