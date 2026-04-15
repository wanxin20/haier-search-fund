"""MCP 服务管理路由 — CRUD + 工具发现 + 已启用服务配置输出。"""

from __future__ import annotations

import logging
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from apps.server.db.session import get_db
from apps.server.middleware.auth import get_current_user
from apps.server.middleware.rbac import require_role
from apps.server.models.enums import UserRole
from apps.server.models.user import User
from apps.server.schemas.mcp_service import (
    McpServiceCreate,
    McpServiceDetailResponse,
    McpServiceDiscoverResponse,
    McpServiceEnabledResponse,
    McpServiceListResponse,
    McpServiceToolItem,
    McpServiceUpdate,
)
from apps.server.models.mcp_service import McpService, McpServiceTool
from apps.server.services.mcp_service_service import McpServiceService
from apps.server.utils.audit import add_audit_log

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/mcp-services", tags=["MCP 服务管理"])


# ── 辅助转换 ──────────────────────────────────────────────────


def _to_detail_response(svc: McpService) -> McpServiceDetailResponse:
    """ORM → McpServiceDetailResponse"""
    return McpServiceDetailResponse(
        id=str(svc.id),
        name=svc.name,
        slug=svc.slug,
        description=svc.description,
        type=svc.type,
        url=svc.url,
        command=svc.command,
        args=svc.args,
        headers=svc.headers,
        env=svc.env,
        is_enabled=svc.is_enabled,
        sort_order=svc.sort_order,
        tool_count=len(svc.tools) if svc.tools else 0,
        created_at=svc.created_at.isoformat() if svc.created_at else None,
        updated_at=svc.updated_at.isoformat() if svc.updated_at else None,
        tools=[
            McpServiceToolItem(
                id=str(t.id),
                tool_name=t.tool_name,
                description=t.description,
                input_schema=t.input_schema,
            )
            for t in (svc.tools or [])
        ],
    )


def _to_tool_item(tool: McpServiceTool) -> McpServiceToolItem:
    """ORM → McpServiceToolItem"""
    return McpServiceToolItem(
        id=str(tool.id),
        tool_name=tool.tool_name,
        description=tool.description,
        input_schema=tool.input_schema,
    )


# ── 公开端点（登录用户） ──────────────────────────────────────


@router.get("/enabled", response_model=McpServiceEnabledResponse)
async def get_enabled_services(
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> McpServiceEnabledResponse:
    """获取所有已启用 MCP 服务配置（Claude Code settings.json 格式）。"""
    data = await McpServiceService.get_enabled_settings(db)
    return McpServiceEnabledResponse(**data)


# ── 管理端点（仅 ADMIN / SUPER_ADMIN） ───────────────────────


@router.get("", response_model=McpServiceListResponse)
async def list_services(
    is_enabled: bool | None = Query(None, description="按启用状态过滤"),
    keyword: str | None = Query(None, description="关键字搜索：名称/标识/描述"),
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> McpServiceListResponse:
    """列出 MCP 服务（含 tool_count）。"""
    items, total = await McpServiceService.list_services(
        db, is_enabled=is_enabled, keyword=keyword
    )
    return McpServiceListResponse(items=items, total=total)


@router.get("/{service_id}", response_model=McpServiceDetailResponse)
async def get_service(
    service_id: UUID,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> McpServiceDetailResponse:
    """获取 MCP 服务详情（含已发现工具列表）。"""
    svc = await McpServiceService.get_service(db, service_id)
    return _to_detail_response(svc)


@router.post("", response_model=McpServiceDetailResponse, status_code=201)
async def create_service(
    body: McpServiceCreate,
    request: Request,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> McpServiceDetailResponse:
    """创建 MCP 服务。"""
    svc = await McpServiceService.create_service(db, **body.model_dump())
    add_audit_log(
        db,
        user_id=_user.id,
        action="MCP_SERVICE_CREATE",
        resource_type="mcp_services",
        resource_id=str(svc.id),
        detail={"name": body.name, "slug": body.slug, "type": body.type},
        request=request,
    )
    return _to_detail_response(svc)


@router.patch("/{service_id}", response_model=McpServiceDetailResponse)
async def update_service(
    service_id: UUID,
    body: McpServiceUpdate,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> McpServiceDetailResponse:
    """更新 MCP 服务。"""
    svc = await McpServiceService.update_service(
        db, service_id, **body.model_dump(exclude_unset=True)
    )
    return _to_detail_response(svc)


@router.delete("/{service_id}", status_code=204)
async def delete_service(
    service_id: UUID,
    request: Request,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> None:
    """删除 MCP 服务（级联删除已发现工具）。"""
    svc = await McpServiceService.get_service(db, service_id)
    svc_name, svc_slug = svc.name, svc.slug  # 删除前缓存
    await McpServiceService.delete_service(db, service_id)
    add_audit_log(
        db,
        user_id=_user.id,
        action="MCP_SERVICE_DELETE",
        resource_type="mcp_services",
        resource_id=str(service_id),
        detail={"name": svc_name, "slug": svc_slug},
        request=request,
    )


@router.post("/{service_id}/discover", response_model=McpServiceDiscoverResponse)
async def discover_tools(
    service_id: UUID,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> McpServiceDiscoverResponse:
    """连接 MCP 服务，发现并存储工具列表。"""
    tools = await McpServiceService.discover_tools(db, service_id)
    return McpServiceDiscoverResponse(
        discovered=len(tools),
        tools=[_to_tool_item(t) for t in tools],
    )


@router.get("/{service_id}/tools", response_model=list[McpServiceToolItem])
async def list_tools(
    service_id: UUID,
    _user: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> list[McpServiceToolItem]:
    """查看已发现的工具列表。"""
    svc = await McpServiceService.get_service(db, service_id)
    return [_to_tool_item(t) for t in (svc.tools or [])]
