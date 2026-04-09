"""审计日志工具 — 提供统一的审计日志写入接口。"""

from __future__ import annotations

import uuid
from typing import Any

from starlette.requests import Request
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.models.audit import AuditLog
from apps.server.utils.request import get_client_ip, get_user_agent


def add_audit_log(
    db: AsyncSession,
    *,
    user_id: uuid.UUID | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    detail: dict[str, Any] | None = None,
    request: Request | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> None:
    """将审计日志 add 到 session（不 flush，由调用者控制事务）。

    传入 request 时自动提取 ip_address 和 user_agent；
    也可直接传入 ip_address/user_agent 覆盖。
    """
    if request is not None:
        ip_address = ip_address or get_client_ip(request)
        user_agent = user_agent or get_user_agent(request)

    log = AuditLog(
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        detail=detail,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.add(log)
