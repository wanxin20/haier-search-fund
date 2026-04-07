# 07 - MCP 服务管理设计方案

> 设计日期：2026-04-07

## 1. 概述

### 1.1 目标

为海尔搜索基金平台提供统一的 MCP（Model Context Protocol）服务管理能力，支持管理员在后台配置任意 MCP 服务（如鲸准数据、Web 搜索等），客户端 Agent 启动时自动拉取并注入 Claude Code 原生 MCP 机制，实现 Agent 对话中实时调用外部数据源。

### 1.2 设计决策

| 决策项 | 选择 | 理由 |
|--------|------|------|
| 配置存储 | 独立 `mcp_services` 表 | 与 `system_config` 解耦，支持多服务管理 |
| 客户端接入 | Claude Code 原生 MCP | 利用 CLI 原生能力，零代理开销 |
| 同步策略 | 启动时拉取 + 手动触发 | 配置变更频率低，无需实时推送 |
| 管理界面 | Admin 一级菜单 | 独立入口，操作直观 |
| 工具发现 | 后端连接 MCP 获取工具列表并持久化 | 管理员可预览服务能力 |

### 1.3 整体数据流

```
Admin 后台 ──CRUD──→ 后端 API ──存储──→ mcp_services 表
                                              │
                          GET /api/mcp-services/enabled
                                              │
                                              ↓
                                     haier_agent 启动
                                              │
                                              ↓
                               写入 ~/.haier-agent/engine/settings.json
                                              │
                                              ↓
                               Claude Code CLI 原生加载 MCP 服务
                                              │
                                              ↓
                               Agent 对话中自动调用 MCP 工具
```

---

## 2. 数据库设计

### 2.1 mcp_services 表（MCP 服务主表）

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| `id` | UUID | PK, DEFAULT gen_random_uuid() | 主键 |
| `name` | VARCHAR(128) | NOT NULL | 展示名称，如"鲸准数据" |
| `slug` | VARCHAR(64) | UNIQUE, NOT NULL | 唯一标识，用作 settings.json 的 key，如 `jingdata-mcp` |
| `description` | TEXT | | 服务功能描述 |
| `type` | VARCHAR(20) | NOT NULL, DEFAULT 'sse' | 连接类型：`sse` / `stdio` |
| `url` | TEXT | | SSE 类型的端点 URL |
| `command` | VARCHAR(256) | | stdio 类型的启动命令 |
| `args` | JSONB | | stdio 类型的命令参数，如 `["-y", "@some/mcp-server"]` |
| `headers` | JSONB | | HTTP 请求头，如 `{"Authorization": "Bearer xxx"}` |
| `env` | JSONB | | 环境变量 |
| `is_enabled` | BOOLEAN | NOT NULL, DEFAULT true | 是否启用 |
| `sort_order` | INT | NOT NULL, DEFAULT 0 | 排序权重 |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | 创建时间 |
| `updated_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | 更新时间 |

### 2.2 mcp_service_tools 表（MCP 服务工具表）

| 字段 | 类型 | 约束 | 说明 |
|------|------|------|------|
| `id` | UUID | PK, DEFAULT gen_random_uuid() | 主键 |
| `service_id` | UUID | FK mcp_services(id) ON DELETE CASCADE, NOT NULL | 所属 MCP 服务 |
| `tool_name` | VARCHAR(128) | NOT NULL | 工具名称，如 `search_company` |
| `description` | TEXT | | 工具功能描述 |
| `input_schema` | JSONB | | 工具的 JSON Schema 入参定义 |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | 创建时间 |
| `updated_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | 更新时间 |

约束：`UNIQUE(service_id, tool_name)`
索引：`idx_mcp_service_tools_service_id ON mcp_service_tools(service_id)`

### 2.3 迁移脚本

文件：`apps/server/db/migrations/011_mcp_services.sql`

```sql
-- ============================================================
-- 011_mcp_services.sql
-- MCP 服务管理 — 服务注册 + 工具发现
-- ============================================================

-- 1. MCP 服务主表
CREATE TABLE IF NOT EXISTS mcp_services (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(128) NOT NULL,
    slug        VARCHAR(64)  NOT NULL UNIQUE,
    description TEXT,
    type        VARCHAR(20)  NOT NULL DEFAULT 'sse',
    url         TEXT,
    command     VARCHAR(256),
    args        JSONB,
    headers     JSONB,
    env         JSONB,
    is_enabled  BOOLEAN NOT NULL DEFAULT true,
    sort_order  INT     NOT NULL DEFAULT 0,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMENT ON TABLE mcp_services IS 'MCP 服务注册表 — 管理所有外部 MCP 服务的连接配置';
COMMENT ON COLUMN mcp_services.slug IS '唯一标识，直接用作 Claude Code settings.json 中 mcpServers 的 key';
COMMENT ON COLUMN mcp_services.type IS '连接类型: sse（HTTP SSE）或 stdio（子进程标准输入输出）';

-- 2. MCP 服务工具表
CREATE TABLE IF NOT EXISTS mcp_service_tools (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    service_id   UUID NOT NULL REFERENCES mcp_services(id) ON DELETE CASCADE,
    tool_name    VARCHAR(128) NOT NULL,
    description  TEXT,
    input_schema JSONB,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(service_id, tool_name)
);

CREATE INDEX IF NOT EXISTS idx_mcp_service_tools_service_id
    ON mcp_service_tools(service_id);

COMMENT ON TABLE mcp_service_tools IS 'MCP 服务工具表 — 通过 discover 发现并持久化的工具列表';

-- ============================================================
-- 验证
-- ============================================================
-- SELECT table_name FROM information_schema.tables
--   WHERE table_name IN ('mcp_services', 'mcp_service_tools');
```

---

## 3. 后端 API 设计

### 3.1 枚举

`apps/server/models/enums.py` 新增：

```python
class McpServiceType(StrEnum):
    """MCP 服务连接类型。"""
    SSE = "sse"      # HTTP Server-Sent Events
    STDIO = "stdio"  # 子进程标准输入输出
```

### 3.2 ORM 模型

文件：`apps/server/models/mcp_service.py`

```python
"""MCP 服务管理模型 — 外部 MCP 服务注册与工具发现。"""
from __future__ import annotations

from typing import Any
from sqlalchemy import String, Text, Boolean, Integer, ForeignKey
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from apps.server.models.base import UUIDMixin, TimestampMixin, Base


class McpService(UUIDMixin, TimestampMixin, Base):
    """MCP 服务注册表。"""
    __tablename__ = "mcp_services"

    name: Mapped[str] = mapped_column(String(128), comment="展示名称")
    slug: Mapped[str] = mapped_column(String(64), unique=True, comment="唯一标识")
    description: Mapped[str | None] = mapped_column(Text, comment="服务描述")
    type: Mapped[str] = mapped_column(String(20), comment="连接类型: sse / stdio")
    url: Mapped[str | None] = mapped_column(Text, comment="SSE 端点 URL")
    command: Mapped[str | None] = mapped_column(String(256), comment="stdio 启动命令")
    args: Mapped[list[str] | None] = mapped_column(JSONB, comment="stdio 命令参数")
    headers: Mapped[dict[str, str] | None] = mapped_column(JSONB, comment="HTTP 请求头")
    env: Mapped[dict[str, str] | None] = mapped_column(JSONB, comment="环境变量")
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, comment="是否启用")
    sort_order: Mapped[int] = mapped_column(Integer, default=0, comment="排序权重")

    # 关联
    tools: Mapped[list[McpServiceTool]] = relationship(
        back_populates="service", cascade="all, delete-orphan"
    )


class McpServiceTool(UUIDMixin, TimestampMixin, Base):
    """MCP 服务工具表 — discover 发现并持久化的工具。"""
    __tablename__ = "mcp_service_tools"

    service_id: Mapped[str] = mapped_column(
        ForeignKey("mcp_services.id", ondelete="CASCADE"), comment="所属 MCP 服务"
    )
    tool_name: Mapped[str] = mapped_column(String(128), comment="工具名称")
    description: Mapped[str | None] = mapped_column(Text, comment="工具描述")
    input_schema: Mapped[dict[str, Any] | None] = mapped_column(JSONB, comment="入参 JSON Schema")

    # 关联
    service: Mapped[McpService] = relationship(back_populates="tools")
```

### 3.3 API 端点

路由文件：`apps/server/routers/mcp_services.py`
挂载路径：`/api/mcp-services`

| 方法 | 路径 | 功能 | 权限 |
|------|------|------|------|
| GET | `/` | 列表（支持 is_enabled 过滤，包含 tool_count） | ADMIN |
| GET | `/{id}` | 详情（含关联的 tools） | ADMIN |
| POST | `/` | 创建服务 | ADMIN |
| PATCH | `/{id}` | 更新服务 | ADMIN |
| DELETE | `/{id}` | 删除服务（级联删除 tools） | ADMIN |
| POST | `/{id}/discover` | 发现工具（连接 MCP 服务获取工具列表并存储） | ADMIN |
| GET | `/{id}/tools` | 查看已发现的工具列表 | ADMIN |
| GET | `/enabled` | 获取所有已启用服务（Claude Code settings.json 格式） | 登录用户 |

### 3.4 Service 层

文件：`apps/server/services/mcp_service_service.py`

关键方法：

```python
class McpServiceService:
    """MCP 服务管理。"""

    @staticmethod
    async def list_services(
        db: AsyncSession, *, is_enabled: bool | None = None
    ) -> list[dict[str, Any]]:
        """列表查询，附带 tool_count。"""

    @staticmethod
    async def get_service(db: AsyncSession, service_id: UUID) -> McpService:
        """获取详情，含关联 tools。"""

    @staticmethod
    async def create_service(db: AsyncSession, **kwargs) -> McpService:
        """创建服务。校验 slug 格式和唯一性。"""

    @staticmethod
    async def update_service(db: AsyncSession, service_id: UUID, **kwargs) -> McpService:
        """更新服务。slug 不可修改。"""

    @staticmethod
    async def delete_service(db: AsyncSession, service_id: UUID) -> None:
        """删除服务（级联删除 tools）。"""

    @staticmethod
    async def discover_tools(db: AsyncSession, service_id: UUID) -> list[McpServiceTool]:
        """连接 MCP 服务，调用 tools/list，全量替换工具记录。"""

    @staticmethod
    async def get_enabled_settings(db: AsyncSession) -> dict[str, Any]:
        """获取所有已启用服务，输出 Claude Code settings.json 格式。"""
```

### 3.5 discover 工具发现流程

```python
async def discover_tools(db: AsyncSession, service_id: UUID) -> list[McpServiceTool]:
    """
    1. 查询 McpService 记录
    2. 根据 type 建立连接：
       - SSE: 通过 httpx 连接 url，按 MCP 协议发送 tools/list 请求
       - STDIO: 启动子进程，通过 stdin/stdout 按 MCP 协议通信
    3. 解析响应，提取 tools 列表
    4. 事务内：DELETE 该服务旧工具 → INSERT 新工具
    5. 返回新工具列表
    """
```

### 3.6 /enabled 端点响应格式

直接输出 Claude Code `settings.json` 所需结构，客户端无需再做转换：

```json
{
  "mcpServers": {
    "jingdata-mcp": {
      "type": "sse",
      "url": "https://mcp.jingdata.com/sse",
      "headers": {
        "Authorization": "Bearer Hpj5142aYVxn1YjEWXVfVjfK8fxMbxLT"
      }
    },
    "another-mcp": {
      "type": "stdio",
      "command": "npx",
      "args": ["-y", "@some/mcp-server"],
      "env": {"API_KEY": "xxx"}
    }
  }
}
```

**转换规则**：
- `slug` → mcpServers 的 key
- `type` → type 字段
- SSE: 输出 `url` + `headers`（headers 为空则不输出）
- STDIO: 输出 `command` + `args` + `env`（空值字段不输出）

---

## 4. 客户端集成设计

### 4.1 同步时机

| 时机 | 触发方式 | 说明 |
|------|----------|------|
| 启动时 | `main.py` 生命周期阶段 | Agent 引擎初始化之前，自动同步 |
| 手动触发 | `POST /agent/settings/sync-mcp` | 管理员在后台修改配置后，前端或用户主动触发 |

### 4.2 同步流程

```
haier_agent 启动
    ↓
GET {server_url}/api/mcp-services/enabled
    ↓ (携带用户 token)
获取 {"mcpServers": {...}}
    ↓
读取现有 settings.json（~/.haier-agent/engine/settings.json）
    ↓
合并 mcpServers 字段（后端配置整体替换，保留本地其他配置项）
    ↓
写回 settings.json
    ↓
Claude Code CLI 启动时自动加载
```

### 4.3 核心实现

新文件：`haier_agent/sync/mcp_sync.py`

```python
async def sync_mcp_services(server_url: str, token: str, config_dir: Path) -> int:
    """从后端拉取已启用的 MCP 服务配置，合并写入 settings.json。

    流程：
    1. GET {server_url}/api/mcp-services/enabled
    2. 读取 {config_dir}/settings.json（不存在则 {}）
    3. 用返回的 mcpServers 整体替换本地 mcpServers 字段
    4. 保留 settings.json 中其他字段不动
    5. 写回文件

    返回同步的服务数量。同步失败时打印警告日志，不阻塞启动。
    """
```

### 4.4 新增客户端 API

| 方法 | 路径 | 功能 |
|------|------|------|
| POST | `/agent/settings/sync-mcp` | 手动触发 MCP 配置同步 |

响应示例：

```json
{
  "synced": 2,
  "services": ["jingdata-mcp", "another-mcp"]
}
```

---

## 5. Admin 前端设计

### 5.1 文件结构

| 文件 | 说明 |
|------|------|
| `src/pages/McpServices.tsx` | MCP 服务管理页面（列表 + 弹窗 + 工具发现） |
| `src/services/mcpServices.ts` | API 调用封装 |
| `src/types/mcpService.ts` | TypeScript 类型定义 |

### 5.2 菜单位置

一级菜单"MCP 服务管理"，与"技能管理"平级。

### 5.3 页面结构

#### 顶部操作栏

- 「新增 MCP 服务」按钮

#### 主表格

| 列名 | 字段 | 说明 |
|------|------|------|
| 服务名称 | `name` | 文本 |
| 标识符 | `slug` | 代码字体展示 |
| 类型 | `type` | Tag 展示：`SSE` / `STDIO` |
| 工具数 | `tool_count` | 数字 Badge，0 时显示灰色 |
| 状态 | `is_enabled` | Switch 开关，直接切换启用/禁用 |
| 描述 | `description` | 超长截断 |
| 更新时间 | `updated_at` | 格式化时间 |
| 操作 | — | 「发现工具」「编辑」「删除」 |

#### 展开行（Table expandable）

点击表格行展开，展示该服务已发现的工具列表：

| 子列 | 说明 |
|------|------|
| 工具名称 | `tool_name`，代码字体 |
| 功能描述 | `description` |
| 入参定义 | `input_schema`，折叠展示 JSON |

### 5.4 新增/编辑表单（Modal 弹窗）

#### 基础字段（始终显示）

- 服务名称（Input，必填）
- 标识符 slug（Input，必填，正则校验 `^[a-z0-9][a-z0-9-]*$`，创建后不可改）
- 连接类型（Radio：SSE / STDIO）
- 描述（TextArea，选填）
- 排序权重（InputNumber，默认 0）

#### SSE 类型时显示

- 端点 URL（Input，必填）
- 请求头（Form.List 动态键值对，如 `Authorization: Bearer xxx`）

#### STDIO 类型时显示

- 启动命令（Input，必填，如 `npx`）
- 命令参数（Form.List 动态列表，如 `["-y", "@some/mcp-server"]`）
- 环境变量（Form.List 动态键值对）

### 5.5 交互细节

| 操作 | 行为 |
|------|------|
| 启用/禁用 Switch | 直接调 PATCH 接口，无需弹窗 |
| 发现工具 | 按钮 loading 状态，成功后刷新展开区域，失败 message.error 提示 |
| 删除 | Modal.confirm 二次确认 |
| 创建后自动发现 | 创建 SSE 类型服务成功后，自动触发一次工具发现 |

---

## 6. 文件变更清单

### 后端新增文件

| 文件路径 | 说明 |
|----------|------|
| `apps/server/db/migrations/011_mcp_services.sql` | 迁移脚本 |
| `apps/server/models/mcp_service.py` | ORM 模型 |
| `apps/server/schemas/mcp_service.py` | Pydantic 请求/响应 Schema |
| `apps/server/services/mcp_service_service.py` | Service 层 |
| `apps/server/routers/mcp_services.py` | API 路由 |

### 后端修改文件

| 文件路径 | 变更 |
|----------|------|
| `apps/server/models/enums.py` | 新增 `McpServiceType` 枚举 |
| `apps/server/models/__init__.py` | 导出新模型 |
| `apps/server/main.py` | 挂载 `/api/mcp-services` 路由 |

### 前端新增文件

| 文件路径 | 说明 |
|----------|------|
| `apps/admin/src/pages/McpServices.tsx` | MCP 服务管理页面 |
| `apps/admin/src/services/mcpServices.ts` | API 调用封装 |
| `apps/admin/src/types/mcpService.ts` | TypeScript 类型 |

### 前端修改文件

| 文件路径 | 变更 |
|----------|------|
| `apps/admin/src/App.tsx` | 新增路由和菜单项 |

### 客户端新增文件

| 文件路径 | 说明 |
|----------|------|
| `haier_agent/sync/mcp_sync.py` | MCP 配置同步模块 |

### 客户端修改文件

| 文件路径 | 变更 |
|----------|------|
| `haier_agent/main.py` | 启动时调用 `sync_mcp_services()` |
| `haier_agent/api/settings.py` | 新增 `POST /agent/settings/sync-mcp` 端点 |
