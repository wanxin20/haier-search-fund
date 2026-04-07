"""HTTP 请求工具 — 提取客户端 IP、User-Agent 等信息。"""

from __future__ import annotations

from starlette.requests import Request


def get_client_ip(request: Request) -> str | None:
    """优先读取 X-Forwarded-For（反向代理场景），回退到 request.client.host。"""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        # X-Forwarded-For 可能包含多个 IP，取第一个（最初的客户端 IP）
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


def get_user_agent(request: Request) -> str | None:
    """获取客户端 User-Agent。"""
    return request.headers.get("user-agent")
