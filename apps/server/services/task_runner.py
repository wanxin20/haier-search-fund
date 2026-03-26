"""Lightweight async task executor with bounded concurrency."""

import asyncio
import logging
from typing import Coroutine

logger = logging.getLogger(__name__)


class TaskRunner:
    """Runs coroutines with a concurrency semaphore; errors are logged, not raised."""

    def __init__(self, max_concurrent: int = 3) -> None:
        self.semaphore = asyncio.Semaphore(max_concurrent)
        self._tasks: dict[str, asyncio.Task[None]] = {}

    async def submit(self, coro: Coroutine[None, None, None], task_id: str) -> None:
        async def _wrapper() -> None:
            async with self.semaphore:
                try:
                    await coro
                except Exception as e:
                    logger.error("Task %s failed: %s", task_id, e)
                finally:
                    self._tasks.pop(task_id, None)

        task = asyncio.create_task(_wrapper())
        self._tasks[task_id] = task

    def cancel(self, task_id: str) -> bool:
        task = self._tasks.pop(task_id, None)
        if task:
            task.cancel()
            return True
        return False

    @property
    def active_tasks(self) -> list[str]:
        return list(self._tasks.keys())


task_runner = TaskRunner(max_concurrent=3)
