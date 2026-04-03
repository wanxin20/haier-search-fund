"""异步任务 Pydantic 响应模型。"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class AsyncTaskResponse(BaseModel):
    """异步任务响应。"""

    id: UUID
    task_type: str
    payload: dict[str, Any]
    status: str
    priority: int
    retry_count: int
    max_retries: int
    run_after: datetime | None = None
    locked_by: str | None = None
    locked_at: datetime | None = None
    result: dict[str, Any] | None = None
    error: str | None = None
    created_at: datetime | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None

    model_config = {"from_attributes": True}
