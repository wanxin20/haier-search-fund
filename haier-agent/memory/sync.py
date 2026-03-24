"""Synchronize memory to the cloud server + offline queue."""

from __future__ import annotations

import json
from typing import Any

from ..sync.cloud_client import CloudClient
from ..sync.queue import SyncQueue
from ..config import AppSettings
from ..utils.logger import get_logger

logger = get_logger(__name__)


class MemorySyncClient:
    """Push local memory changes to the server, with offline queue fallback."""

    def __init__(self, settings: AppSettings):
        self.cloud = CloudClient(settings)
        self.queue = SyncQueue(settings.db_path)

    async def push_memory(self, key: str, value: str, category: str) -> bool:
        """Attempt to push a memory item to the server.

        Falls back to the offline queue if the server is unreachable.
        """
        payload = {"key": key, "value": value, "category": category}
        try:
            await self.cloud.post("/memory", payload)
            logger.info("memory_synced", key=key)
            return True
        except Exception as exc:
            logger.warning("memory_sync_failed_queued", key=key, error=str(exc))
            self.queue.enqueue(
                action="push_memory",
                payload=payload,
                idempotency_key=f"mem:{key}",
            )
            return False

    async def extract_and_push(
        self, session_id: str, messages: list[dict[str, Any]]
    ) -> None:
        """Extract entity-fact pairs from recent messages and push them.

        This is a simplified extraction — a production system would use
        an LLM call for NER + fact extraction.
        """
        # Combine recent assistant messages
        texts = [
            m["content"]
            for m in messages
            if m.get("role") == "assistant" and isinstance(m.get("content"), str)
        ]
        if not texts:
            return

        combined = "\n".join(texts[-5:])  # last 5 assistant messages

        # Simple heuristic: extract lines that look like "Entity: Fact"
        for line in combined.split("\n"):
            line = line.strip()
            if ":" in line and len(line) < 200:
                parts = line.split(":", 1)
                key = parts[0].strip().strip("-*# ")
                value = parts[1].strip()
                if key and value and len(key) > 1:
                    await self.push_memory(key, value, "extracted")

    async def flush_queue(self) -> int:
        """Process pending items in the offline queue. Returns count of flushed items."""
        pending = self.queue.get_pending()
        flushed = 0
        for item in pending:
            try:
                payload = json.loads(item["payload"]) if isinstance(item["payload"], str) else item["payload"]
                await self.cloud.post(f"/{item['action']}", payload)
                self.queue.mark_done(item["id"])
                flushed += 1
            except Exception as exc:
                self.queue.mark_retry(item["id"])
                logger.warning("queue_flush_retry", id=item["id"], error=str(exc))
        return flushed
